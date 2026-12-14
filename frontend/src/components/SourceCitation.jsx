import React, { useState } from 'react';
import { ChevronDown, ChevronUp, ExternalLink, FileText } from 'lucide-react';

export default function SourceCitation({ citation, onOpenPagePreview }) {
  const [expanded, setExpanded] = useState(false);
  const score = Number.isFinite(citation.relevance_score)
    ? Math.round(citation.relevance_score * 100)
    : null;
  const pageLabel = citation.page_range || `Page ${citation.page_number}`;

  return (
    <article className="citation-card">
      <div className="citation-card-main">
        <div className="citation-file-icon"><FileText size={15} /></div>
        <div className="citation-info">
          <div className="citation-title-row">
            <strong title={citation.document_name}>{citation.document_name}</strong>
            <span className="citation-id">{citation.citation_id}</span>
          </div>
          <span className="citation-page">{pageLabel}</span>
        </div>
        <div className="citation-controls">
          {score !== null && <span className="citation-score">{score}% match</span>}
          <button
            className="citation-preview"
            onClick={() => onOpenPagePreview(
              citation.document_id,
              citation.document_name,
              citation.page_number || 1
            )}
            title="Preview cited PDF page"
          >
            <ExternalLink size={13} />
            <span>View</span>
          </button>
          {citation.excerpt && (
            <button
              className="icon-button citation-expand"
              onClick={() => setExpanded((value) => !value)}
              aria-expanded={expanded}
              title={expanded ? 'Hide excerpt' : 'Show excerpt'}
              aria-label={expanded ? 'Hide source excerpt' : 'Show source excerpt'}
            >
              {expanded ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
            </button>
          )}
        </div>
      </div>
      {expanded && <p className="citation-excerpt">{citation.excerpt}</p>}
    </article>
  );
}
