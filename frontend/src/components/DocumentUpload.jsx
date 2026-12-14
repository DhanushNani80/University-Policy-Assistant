import React, { useState, useRef } from 'react';
import { Upload, CheckCircle2, AlertCircle, Loader2 } from 'lucide-react';

export default function DocumentUpload({ onUploadSuccess }) {
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [successMessage, setSuccessMessage] = useState('');
  const fileInputRef = useRef(null);

  const validateAndUpload = async (file) => {
    setErrorMessage('');
    setSuccessMessage('');

    if (!file) return;

    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setErrorMessage('Invalid format. Please upload a PDF file (.pdf).');
      return;
    }

    const maxBytes = 25 * 1024 * 1024;
    if (file.size > maxBytes) {
      setErrorMessage('File exceeds the 25 MB limit. Please upload a smaller document.');
      return;
    }

    setUploading(true);
    try {
      await onUploadSuccess(file);
      setSuccessMessage(`"${file.name}" uploaded. Ingestion in progress.`);
      setTimeout(() => setSuccessMessage(''), 6000);
    } catch (err) {
      const raw = err.message || '';
      // Give a clearer message for network-level failures
      if (raw.toLowerCase().includes('failed to fetch') || raw.toLowerCase().includes('networkerror')) {
        setErrorMessage(
          'Could not reach the policy service. Check that the backend is running, then try again.'
        );
      } else {
        setErrorMessage(raw || 'Upload failed. Please try again.');
      }
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => setIsDragging(false);

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files?.[0]) validateAndUpload(e.dataTransfer.files[0]);
  };

  const handleKeyDown = (e) => {
    if ((e.key === 'Enter' || e.key === ' ') && !uploading) {
      e.preventDefault();
      fileInputRef.current?.click();
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files?.[0]) validateAndUpload(e.target.files[0]);
  };

  const zoneClass = [
    'upload-zone',
    isDragging ? 'upload-zone--dragging' : '',
    uploading ? 'upload-zone--uploading' : ''
  ].filter(Boolean).join(' ');

  return (
    <div>
      <div className="section-label">Upload Policy Document</div>

      {/* Drop Zone */}
      <div
        className={zoneClass}
        role="button"
        tabIndex={uploading ? -1 : 0}
        aria-label="Upload a university policy PDF"
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onKeyDown={handleKeyDown}
        onClick={() => !uploading && fileInputRef.current?.click()}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          style={{ display: 'none' }}
          onChange={handleFileChange}
          disabled={uploading}
        />

        <div className="upload-zone__icon">
          {uploading
            ? <Loader2 size={18} className="animate-spin" />
            : <Upload size={18} />
          }
        </div>

        <div className="upload-zone__title">
          {uploading ? 'Uploading document…' : 'Drop a PDF here or browse'}
        </div>
        <div className="upload-zone__hint">{uploading ? 'The file is being sent securely to the policy service' : 'PDF only · Up to 25 MB'}</div>
        {uploading && <div className="upload-indeterminate" aria-label="Upload in progress"><span /></div>}
      </div>

      {/* Error */}
      {errorMessage && (
        <div className="alert alert-err animate-fade-in" style={{ marginTop: '8px' }}>
          <AlertCircle size={14} style={{ flexShrink: 0, marginTop: '1px' }} />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Success */}
      {successMessage && (
        <div className="alert alert-ok animate-fade-in" style={{ marginTop: '8px' }}>
          <CheckCircle2 size={14} style={{ flexShrink: 0, marginTop: '1px' }} />
          <span>{successMessage}</span>
        </div>
      )}
    </div>
  );
}
