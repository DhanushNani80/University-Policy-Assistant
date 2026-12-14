import React from 'react';
import { GraduationCap, Database, PanelRight } from 'lucide-react';

export default function Header({
  indexedCount = 0,
  totalCount = 0,
  activeModel = '',
  onToggleSidebar,
  sidebarOpen
}) {
  return (
    <header className="app-header">
      {/* Brand */}
      <div className="app-header__brand">
        <div className="app-header__logo">
          <GraduationCap size={18} color="#ffffff" strokeWidth={2} />
        </div>
        <div>
          <div className="app-header__title">University Policy Assistant</div>
          <div className="app-header__subtitle">
            RAG-grounded policy Q&amp;A — answers backed by official documents
          </div>
        </div>
      </div>

      {/* Right controls */}
      <div className="app-header__right">
        {/* Indexed count pill */}
        <div className="stat-pill">
          <Database size={12} />
          <span>
            <strong>{indexedCount}</strong> of {totalCount} indexed
          </span>
        </div>

        {/* Active model pill */}
        {activeModel && (
          <div className="stat-pill" style={{ fontFamily: 'var(--font-mono)', fontSize: '11px' }}>
            {activeModel.includes('openai/gpt-oss-120b')
              ? 'Groq – GPT‑OSS 120B'
              : activeModel.includes('claude-')
                ? activeModel.replace('claude-', 'Claude ')
                : activeModel}
          </div>
        )}

        {/* Documents panel toggle */}
        <button
          className={`btn btn-secondary btn-sm${sidebarOpen ? ' btn-primary' : ''}`}
          onClick={onToggleSidebar}
          title="Toggle document management panel"
          style={sidebarOpen ? {} : {}}
        >
          <PanelRight size={14} />
          <span>Documents</span>
        </button>
      </div>
    </header>
  );
}
