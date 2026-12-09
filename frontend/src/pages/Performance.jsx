import React from "react";
import { api } from "../api";
import { Panel, Resource, Title, number, percentage, utc, useResource } from "../components/ForecastUI";

function GroupMetrics({ title, groups, lead }) {
  return <Panel title={title} subtitle="Held-out October–December 2025 results.">
    <div className="table-wrap" tabIndex={0} role="region" aria-label="Detailed performance table"><table><thead><tr><th>{lead ? "Lead" : "City"}</th><th>Rows</th><th>Busts</th><th>Average precision</th><th>Recall</th><th>Sample note</th></tr></thead>
      <tbody>{Object.entries(groups).map(([name, group]) => {
        const m = group.classification;
        return <tr key={name}><th scope="row">{lead ? `Day ${name}` : name}</th><td>{number(m.rows)}</td><td>{m.positive_events}</td>
          <td>{number(m.average_precision, 3)}</td><td>{percentage(m.recall)}</td>
          <td>{!m.positive_events || m.positive_events === m.rows ? "Single class; ranking undefined" :
            m.flags.includes("fewer_than_20_positive_rows") ? "Fewer than 20 busts" : "—"}</td></tr>;
      })}</tbody>
    </table></div>
  </Panel>;
}

export default function Performance({ model }) {
  const bench = useResource("benchmarks", api.benchmarks);
  return <>
    <Title title="Model performance" description="Frozen chronological evaluation against ECMWF ERA5 gridded reanalysis." />
    <Resource state={bench} label="Model benchmark">{(report) => {
      const { classification: m, historical_rate_baseline: base, always_normal_baseline: normal, coverage } = report.test.overall;
      const [tn, fp, fn, tp] = m.confusion_matrix_tn_fp_fn_tp;
      const parts = Object.entries(report.dataset_partitions);
      return <>
        <div className="summary-grid metrics">
          <div className="summary"><span>Average precision</span><strong>{number(m.average_precision, 3)}</strong><small>Historical rate baseline {number(base.average_precision, 3)}</small></div>
          <div className="summary"><span>Precision</span><strong>{percentage(m.precision)}</strong><small>Of issued flags</small></div>
          <div className="summary"><span>Recall</span><strong>{percentage(m.recall)}</strong><small>Of actual busts detected</small></div>
          <div className="summary"><span>F1 score</span><strong>{number(m.f1, 3)}</strong><small>{coverage.positive_events} bust rows in {number(coverage.rows)} test records</small></div>
        </div>
        <div className="two-col">
          <Panel title="Classification benchmark"><div className="table-wrap" tabIndex={0} role="region" aria-label="Classification benchmark table"><table><thead><tr><th>Model</th><th>Avg. precision</th><th>ROC-AUC</th><th>Brier</th></tr></thead><tbody>
            {[["Calibrated logistic", m], ["Historical rate", base], ["Always normal", normal]].map(([name, row]) =>
              <tr key={name}><th scope="row">{name}</th><td>{number(row.average_precision, 3)}
                {Number.isFinite(row.average_precision) && <span className="benchmark-meter" aria-hidden="true"><i style={{ width: `${100 * row.average_precision}%` }} /></span>}
              </td><td>{number(row.roc_auc, 3)}</td><td>{number(row.brier, 4)}</td></tr>)}
          </tbody></table></div></Panel>
          <Panel title="Test confusion matrix" subtitle="Rows show the actual outcome. Columns show model classification.">
            <div className="table-wrap" tabIndex={0} role="region" aria-label="Confusion matrix"><table className="matrix"><thead><tr><th>Actual outcome</th><th>Below threshold</th><th>Bust flagged</th></tr></thead>
              <tbody><tr><th scope="row">No bust</th><td className="matrix-match"><strong>{number(tn)}</strong><small>True negatives</small></td>
                <td className="matrix-miss"><strong>{number(fp)}</strong><small>False positives</small></td></tr>
                <tr><th scope="row">Bust</th><td className="matrix-miss"><strong>{number(fn)}</strong><small>False negatives</small></td>
                  <td className="matrix-match"><strong>{number(tp)}</strong><small>True positives</small></td></tr></tbody></table></div>
          </Panel>
        </div>
        <Panel title="Model and data coverage" subtitle={`${number(parts.reduce((n, [, x]) => n + x.rows, report.purged_rows_excluded))} dataset rows, including ${number(report.purged_rows_excluded)} purged rows.`}>
          <Resource state={model} label="Model information">{(info) => <div className="model-copy">
            <p><strong>{info.classifier}</strong> · {info.model_version} · Threshold {percentage(info.probability_threshold)}</p><p>{info.bust_definition}</p>
            <p>Candidate selection used chronological validation average precision.</p>
          </div>}</Resource>
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Dataset partitions table"><table><thead><tr><th>Partition</th><th>First initialization</th><th>Last initialization</th><th>Rows</th><th>Cycles</th><th>Busts</th></tr></thead>
            <tbody>{parts.map(([name, row]) => <tr key={name}><th scope="row" className="capitalize">{name}</th><td>{utc(row.first_init)}</td><td>{utc(row.last_init)}</td><td>{number(row.rows)}</td><td>{number(row.cycles)}</td><td>{number(row.positive_events)}</td></tr>)}</tbody>
          </table></div>
        </Panel>
        <GroupMetrics title="Performance by city" groups={report.test.by_city} />
        <GroupMetrics title="Performance by lead" groups={report.test.by_lead_day} lead />
        {model.data && <Panel title="Model limitations"><ul className="limitations">{model.data.limitations.map((item) => <li key={item}>{item}</li>)}</ul></Panel>}
      </>;
    }}</Resource>
  </>;
}
