import React, { useMemo, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Clock3,
  FileText,
  LoaderCircle,
  RefreshCw,
  RotateCw,
  Search,
  Trash2,
  ExternalLink
} from 'lucide-react';

function getStatusBadge(status, errorMessage) {
  if (status === 'INDEXED') {
    return <span className="badge badge-ok"><CheckCircle2 size={12} /> Indexed</span>;
  }
  if (status === 'PROCESSING') {
    return <span className="badge badge-warn"><LoaderCircle size={12} className="animate-spin" /> Processing</span>;
  }
  if (status === 'FAILED') {
    return <span className="badge badge-err" title={errorMessage || 'Processing failed'}><AlertCircle size={12} /> Failed</span>;
  }
  return <span className="badge badge-neutral"><Clock3 size={12} /> Uploaded</span>;
}

function formatUploadDate(value) {
  if (!value) return 'Upload date unavailable';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return 'Upload date unavailable';
  return `Added ${date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}`;
}

export default function DocumentList({
  documents = [],
  loading = false,
  onRefresh,
  onReprocess,
  onDelete,
  onOpenPagePreview
}) {
  const [deleteConfirmDoc, setDeleteConfirmDoc] = useState(null);
  const [actionLoadingId, setActionLoadingId] = useState(null);
  const [searchText, setSearchText] = useState('');
  const [actionError, setActionError] = useState('');

  const filteredDocuments = useMemo(() => {
    const query = searchText.trim().toLowerCase();
    if (!query) return documents;
    return documents.filter((document) => document.original_filename.toLowerCase().includes(query));
  }, [documents, searchText]);

  const handleReprocess = async (documentId) => {
    setActionLoadingId(documentId);
    setActionError('');
    try {
      await onReprocess(documentId);
    } catch (error) {
      setActionError(error.message || 'Could not reprocess this document.');
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleDeleteConfirm = async () => {
    if (!deleteConfirmDoc) return;
    setActionLoadingId(deleteConfirmDoc.document_id);
    setActionError('');
    try {
      await onDelete(deleteConfirmDoc.document_id);
      setDeleteConfirmDoc(null);
    } catch (error) {
      setActionError(error.message || 'Could not delete this document.');
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleRefresh = async () => {
    setActionError('');
    try {
      await onRefresh();
    } catch (error) {
      setActionError(error.message || 'Could not refresh the document list.');
    }
  };

  return (
    <section className="documents-list-section">
      <div className="documents-list-heading">
        <div>
          <h3>Indexed documents</h3>
          <span>{documents.length} {documents.length === 1 ? 'document' : 'documents'}</span>
        </div>
        <button
          className="icon-button refresh-button"
          onClick={handleRefresh}
          disabled={loading}
          aria-label="Refresh document list"
          title="Refresh document list"
        >
          <RefreshCw size={15} className={loading ? 'animate-spin' : ''} />
        </button>
      </div>

      <label className="document-search">
        <Search size={15} />
        <input
          type="search"
          placeholder="Search documents"
          value={searchText}
          onChange={(event) => setSearchText(event.target.value)}
          aria-label="Search documents"
        />
        {searchText && (
          <button type="button" className="search-clear" onClick={() => setSearchText('')} aria-label="Clear search">×</button>
        )}
      </label>

      {actionError && (
        <div className="document-action-error" role="alert">
          <AlertCircle size={14} />
          <span>{actionError}</span>
          <button onClick={() => setActionError('')} aria-label="Dismiss error">×</button>
        </div>
      )}

      <div className="document-list-scroll">
        {documents.length === 0 ? (
          <div className="document-empty-state">
            <div className="empty-file-icon"><FileText size={21} /></div>
            <strong>No policy documents yet</strong>
            <p>Upload an official university PDF to make it searchable for grounded answers.</p>
          </div>
        ) : filteredDocuments.length === 0 ? (
          <div className="document-empty-state document-empty-search">
            <Search size={19} />
            <strong>No matching documents</strong>
            <p>Try a different title or clear your search.</p>
          </div>
        ) : (
          filteredDocuments.map((document) => {
            const busy = actionLoadingId === document.document_id;
            return (
              <article className="document-card" key={document.document_id}>
                <div className="document-card-heading">
                  <div className="pdf-icon"><FileText size={18} /></div>
                  <div className="document-card-title">
                    <strong title={document.original_filename}>{document.original_filename}</strong>
                    <span>{formatUploadDate(document.upload_timestamp)}</span>
                  </div>
                  {getStatusBadge(document.processing_status, document.error_message)}
                </div>
                <div className="document-card-meta">
                  <span>{document.page_count || 0} pages</span>
                  <span className="meta-separator" />
                  <span>{document.chunk_count || 0} chunks</span>
                  {document.file_size_bytes > 0 && (
                    <>
                      <span className="meta-separator" />
                      <span>{document.file_size_bytes < 1024 * 1024
                        ? `${Math.max(1, Math.round(document.file_size_bytes / 1024))} KB`
                        : `${(document.file_size_bytes / (1024 * 1024)).toFixed(1)} MB`}
                      </span>
                    </>
                  )}
                </div>
                {document.processing_status === 'FAILED' && document.error_message && (
                  <div className="document-error-detail">{document.error_message}</div>
                )}
                <div className="document-card-actions">
                  {document.processing_status === 'INDEXED' && (
                    <button
                      className="doc-action-button"
                      onClick={() => onOpenPagePreview(document.document_id, document.original_filename, 1)}
                      title="Preview first page"
                    >
                      <ExternalLink size={13} /> Preview
                    </button>
                  )}
                  <button
                    className="doc-action-button"
                    onClick={() => handleReprocess(document.document_id)}
                    disabled={busy || document.processing_status === 'PROCESSING'}
                    title="Reprocess this PDF"
                  >
                    <RotateCw size={13} className={busy ? 'animate-spin' : ''} /> Reprocess
                  </button>
                  <button
                    className="doc-action-button doc-action-delete"
                    onClick={() => setDeleteConfirmDoc(document)}
                    disabled={busy}
                    title="Delete this PDF"
                  >
                    <Trash2 size={13} /> Delete
                  </button>
                </div>
              </article>
            );
          })
        )}
      </div>

      {deleteConfirmDoc && (
        <div className="modal-overlay" onClick={() => !actionLoadingId && setDeleteConfirmDoc(null)}>
          <section
            className="modal-box confirm-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-title"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="confirm-icon"><AlertCircle size={20} /></div>
            <h2 id="delete-title">Delete this document?</h2>
            <p>
              <strong>{deleteConfirmDoc.original_filename}</strong> will be removed from the library and its search index rebuilt.
            </p>
            <div className="confirm-actions">
              <button className="btn btn-secondary" onClick={() => setDeleteConfirmDoc(null)} disabled={Boolean(actionLoadingId)}>Cancel</button>
              <button className="btn btn-danger" onClick={handleDeleteConfirm} disabled={Boolean(actionLoadingId)}>
                {actionLoadingId ? <LoaderCircle size={14} className="animate-spin" /> : <Trash2 size={14} />}
                Delete document
              </button>
            </div>
          </section>
        </div>
      )}
    </section>
  );
}
