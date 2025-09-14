// frontend/src/components/JobStatus.jsx
import React, { useEffect, useRef } from 'react';

function withParam(url, key, value) {
  if (!url) return url;
  const hasQuery = url.includes('?');
  const sep = hasQuery ? '&' : '?';
  // avoid duplicating the param
  const urlObj = new URL(url, window.location.origin);
  urlObj.searchParams.set(key, value);
  return urlObj.toString();
}

export default function JobStatus({ job }) {
  if (!job) return null;

  const { status, progress = 0, links } = job;
  const done = status === 'complete';
  const failed = status === 'failed';
  const previewRef = useRef(null);

  useEffect(() => {
    if (done && links?.['resume.pdf'] && previewRef.current) {
      previewRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, [done, links]);

  // Build preview/download URLs when ready
  const pdfLink = links?.['resume.pdf'];
  const previewUrl = pdfLink ? withParam(pdfLink, 'mode', 'inline') : null;

  // For downloads, add ?mode=download to each link
  const downloadEntries = links
    ? Object.entries(links).map(([name, url]) => [name, withParam(url, 'mode', 'download')])
    : [];

  return (
    <div className="card" style={{ marginTop: 16 }}>
      <div className="status">
        <span className="pill">
          <span className={`dot ${done ? 'ok' : ''}`}></span>
          {failed ? 'Failed' : (done ? 'Ready' : 'Processing…')} ({progress}%)
        </span>
      </div>

      {failed && (
        <div className="hint" style={{ marginTop: 8 }}>
          Something went wrong. Try again or tweak your input.
        </div>
      )}

      {/* Inline PDF preview of the compiled Tectonic output */}
      {done && previewUrl && (
        <div ref={previewRef} className="preview">
          <div className="preview-header">
            <div className="preview-title">Preview</div>
            <div className="preview-sub">Compiled PDF (inline)</div>
          </div>
          <div className="preview-body">
            <iframe
              title="resume-preview"
              src={previewUrl}
              className="preview-frame"
              // sandbox helps prevent downloads/navigation in some browsers; optional
              // sandbox="allow-scripts allow-same-origin"
            />
          </div>
        </div>
      )}

      {/* Download links */}
      {done && downloadEntries.length > 0 && (
        <div className="links" style={{ marginTop: 12 }}>
          {downloadEntries.map(([name, url]) => (
            <a className="link" key={name} href={url} download={name} rel="noreferrer">
              Download {name.toUpperCase()}
            </a>
          ))}
        </div>
      )}
    </div>
  );
}
