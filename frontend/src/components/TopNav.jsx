import React from "react";
import { PAGES, REGIONS } from "../data";

/* ============================================================
   Shared top nav — page tabs + locations slidebar toggle + sound switch.
   ============================================================ */
export default function TopNav({
  activePage,
  onNavigate,
  sidebarOpen,
  onToggleSidebar,
  audioOn,
  onToggleAudio,
}) {
  return (
    <div className="topnav">
      <div className="flex center gap12">
        {/* Smooth Locations Slidebar Toggle Button */}
        <button
          className={`topnav-locations-btn${sidebarOpen ? " active" : ""}`}
          onClick={onToggleSidebar}
          title={sidebarOpen ? "Hide locations sidebar" : "Show all monitored locations permanently"}
          aria-expanded={sidebarOpen}
        >
          <span className="tlb-icon">📍</span>
          <span className="tlb-text">{sidebarOpen ? "Hide Locations" : "Locations"}</span>
          <span className="tlb-badge">{REGIONS.length}</span>
        </button>

        <div className="topnav-tabs">
          {PAGES.map((p) => (
            <button
              key={p.id}
              className={p.id === activePage ? "active" : ""}
              onClick={() => onNavigate(p.id)}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      <div className="topnav-right">
        <label className="sound-switch" title={audioOn ? "Mute weather ambience" : "Play weather ambience"}>
          <span className="sound-switch-label">Sound</span>
          <span className={`sound-switch-track${audioOn ? " on" : ""}`} role="switch" aria-checked={audioOn} onClick={onToggleAudio}>
            <span className="sound-switch-thumb" />
          </span>
        </label>
      </div>
    </div>
  );
}
