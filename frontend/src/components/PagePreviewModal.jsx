import React, { useEffect, useState } from 'react';
import { X, Download, FileText, ZoomIn, ZoomOut, AlertCircle, Loader2 } from 'lucide-react';
import { getPageImageUrl, getPdfDownloadUrl } from '../services/api';

export default function PagePreviewModal({
  isOpen,
  onClose,
  documentId,
  documentName,
  pageNumber
}) {
  const [zoom, setZoom] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    setLoading(true);
    setError(false);
    setZoom(1);
  }, [isOpen, documentId, pageNumber]);

  if (!isOpen || !documentId) return null;

  const imageUrl = getPageImageUrl(documentId, pageNumber);
  const downloadUrl = getPdfDownloadUrl(documentId);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="modal-box page-preview-content"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="modal-header">
          <div className="page-preview-title">
            <FileText size={16} className="page-preview-file-icon" />
            <div className="page-preview-heading">
              <div
                className="modal-title"
                title={documentName}
              >
                {documentName}
              </div>
              <div className="page-preview-subtitle">
                Page {pageNumber} — Official Policy Source
              </div>
            </div>
          </div>

          <div className="page-preview-toolbar">
            {/* Zoom controls */}
            <div className="preview-zoom-control">
              <button
                className="icon-button"
                onClick={() => setZoom(prev => Math.max(0.6, prev - 0.2))}
                title="Zoom out"
              >
                <ZoomOut size={14} />
              </button>
              <span className="preview-zoom-level">
                {Math.round(zoom * 100)}%
              </span>
              <button
                className="icon-button"
                onClick={() => setZoom(prev => Math.min(2.0, prev + 0.2))}
                title="Zoom in"
              >
                <ZoomIn size={14} />
              </button>
            </div>

            <a
              href={downloadUrl}
              download={documentName}
              className="btn btn-secondary btn-sm preview-download"
              style={{ textDecoration: 'none' }}
            >
              <Download size={13} />
              Download PDF
            </a>

            <button
              className="icon-button"
              onClick={onClose}
              title="Close"
            >
              <X size={18} />
            </button>
          </div>
        </div>

        {/* Page Image Viewport */}
        <div className="page-preview-viewport">
          {loading && !error && (
            <div className="page-preview-state">
              <Loader2 className="animate-spin" size={20} />
              <span>Rendering PDF page…</span>
            </div>
          )}

          {error && (
            <div className="page-preview-state page-preview-error">
              <AlertCircle size={28} />
              <p>Failed to render page preview.</p>
              <a href={downloadUrl} className="btn btn-secondary btn-sm" style={{ textDecoration: 'none' }}>
                <Download size={13} /> Download PDF to inspect directly
              </a>
            </div>
          )}

          <img
            src={imageUrl}
            alt={`${documentName} — Page ${pageNumber}`}
            className="page-preview-image"
            style={{ transform: `scale(${zoom})`, display: loading || error ? 'none' : 'block' }}
            onLoad={() => setLoading(false)}
            onError={() => { setLoading(false); setError(true); }}
          />
        </div>
      </div>
    </div>
  );
}
