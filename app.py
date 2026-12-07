import streamlit as st
import pandas as pd
import numpy as np
import xgboost as xgb
import joblib
import plotly.graph_objects as go
import plotly.express as px
import os

# Page Configuration
st.set_page_config(
    page_title="Meta-Diagnostic Reliability Engine | SIH 2026",
    page_icon="⛈️",
    layout="wide"
)

# Custom Styling
st.markdown("""
    <style>
    .main { padding: 1.5rem; }
    .stMetric { background-color: #f8f9fa; border-radius: 8px; padding: 10px; border: 1px solid #e9ecef; }
    </style>
""", unsafe_allow_html=True)

st.title("⛈️ Meta-Diagnostic Reliability Engine")
st.caption("Real-Time Weather Forecast Bust Detection & Error Magnitude Estimation")
st.markdown("---")

# Load Production Models
@st.cache_resource
def load_models():
    models_dir = "models"
    clf_pkl = os.path.join(models_dir, "calibrated_classifier.pkl")
    clf_json = os.path.join(models_dir, "xgboost_bust_classifier.json")
    reg_json = os.path.join(models_dir, "xgboost_expected_error_regressor.json")

    # Regressor
    reg = xgb.XGBRegressor()
    reg.load_model(reg_json)

    # Classifier
    if os.path.exists(clf_pkl):
        clf = joblib.load(clf_pkl)
    else:
        clf = xgb.XGBClassifier()
        clf.load_model(clf_json)

    return clf, reg

try:
    clf, reg = load_models()
    st.sidebar.success("✅ Models Loaded Successfully")
except Exception as e:
    st.error(f"Error loading models from 'models/': {e}")
    st.stop()

# Sidebar: Input Features
st.sidebar.header("📊 Input Forecast Parameters")

lead_time = st.sidebar.slider("Lead Time (Days)", min_value=1, max_value=7, value=3)
forecast_rain = st.sidebar.number_input("Forecasted Rainfall (mm)", min_value=0.0, max_value=500.0, value=52.4, step=1.0)
tmax = st.sidebar.slider("Max Temperature (°C)", min_value=10.0, max_value=50.0, value=34.5)
tmin = st.sidebar.slider("Min Temperature (°C)", min_value=0.0, max_value=40.0, value=24.1)
ensemble_spread = st.sidebar.slider("Ensemble Spread", min_value=0.0, max_value=30.0, value=8.1)
pressure_zscore = st.sidebar.slider("Pressure Z-Score Anomaly", min_value=-5.0, max_value=5.0, value=-1.8)

# Compute derived values
diurnal_temp_range = tmax - tmin
temp_mean = (tmax + tmin) / 2.0

# Extract Expected Feature Names from Model Signature
try:
    feature_names = reg.get_booster().feature_names
except AttributeError:
    feature_names = ["lead_time_days", "forecast_rain", "tmax", "tmin", "diurnal_temp_range", "temp_mean", "ensemble_spread", "pressure_zscore"]

# Construct Dataframe
input_dict = {col: 0.0 for col in feature_names}
input_dict.update({
    "lead_time_days": lead_time,
    "forecast_rain": forecast_rain,
    "tmax": tmax,
    "tmin": tmin,
    "diurnal_temp_range": diurnal_temp_range,
    "temp_mean": temp_mean,
    "ensemble_spread": ensemble_spread,
    "pressure_zscore": pressure_zscore
})

input_df = pd.DataFrame([input_dict])[feature_names]

# Run Real-Time Inference
bust_prob = clf.predict_proba(input_df)[0][1] * 100.0
expected_error = reg.predict(input_df)[0]

# Primary Metrics Display
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Forecast Bust Probability", f"{bust_prob:.1f}%", delta="High Risk" if bust_prob > 50 else "Low Risk", delta_color="inverse")

with col2:
    st.metric("Expected Error Magnitude", f"{expected_error:.2f} mm")

with col3:
    adjusted_lower = max(0.0, forecast_rain - expected_error)
    adjusted_upper = forecast_rain + expected_error
    st.metric("Adjusted Rain Range", f"{adjusted_lower:.1f} - {adjusted_upper:.1f} mm")

with col4:
    st.metric("Diurnal Temp Range", f"{diurnal_temp_range:.1f} °C")

st.markdown("---")

# Visualizations Layout
v_col1, v_col2 = st.columns(2)

with v_col1:
    st.subheader("🎯 Forecast Reliability Gauge")
    fig_gauge = go.Figure(go.Indicator(
        mode="gauge+number",
        value=bust_prob,
        domain={'x': [0, 1], 'y': [0, 1]},
        title={'text': "Bust Risk Index (%)"},
        gauge={
            'axis': {'range': [0, 100]},
            'bar': {'color': "#dc3545" if bust_prob > 50 else "#28a745"},
            'steps': [
                {'range': [0, 30], 'color': "#e2f0d9"},
                {'range': [30, 70], 'color': "#fff2cc"},
                {'range': [70, 100], 'color': "#fce4d6"}
            ],
        }
    ))
    fig_gauge.update_layout(height=300, margin=dict(l=20, r=20, t=30, b=20))
    st.plotly_chart(fig_gauge, use_container_width=True)

with v_col2:
    st.subheader("📏 Expected Error vs Raw Forecast")
    fig_bar = go.Figure(data=[
        go.Bar(name='Raw Forecast Rain', x=['Precipitation'], y=[forecast_rain], marker_color='#007bff'),
        go.Bar(name='Expected Error Margin', x=['Precipitation'], y=[expected_error], marker_color='#ffc107')
    ])
    fig_bar.update_layout(barmode='group', height=300, margin=dict(l=20, r=20, t=30, b=20), yaxis_title="Rainfall (mm)")
    st.plotly_chart(fig_bar, use_container_width=True)

# Raw Data Preview
with st.expander("🔍 Inspect Full Feature Vector Payload"):
    st.dataframe(input_df)

