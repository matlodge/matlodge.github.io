import { useEffect, useRef, useState } from "react";
import type { SelectedSample } from "../types";
import { formatFormula } from "../lib/formula";
import { downloadSampleArchive, sampleDataFiles } from "../lib/sampleExport";

interface DownloadDialogProps {
  selected: SelectedSample[];
  onClose: () => void;
}

export function DownloadDialog({ selected, onClose }: DownloadDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (!dialog.open) dialog.showModal();

    const handleClose = () => onClose();
    dialog.addEventListener("close", handleClose);

    return () => {
      dialog.removeEventListener("close", handleClose);
    };
  }, [onClose]);

  const handleDownload = () => {
    try {
      downloadSampleArchive(selected);
      onClose();
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Could not create the ZIP file.",
      );
    }
  };

  return (
    <dialog
      ref={dialogRef}
      className="modal-dialog"
      aria-labelledby="download-dialog-title"
    >
      <div className="modal-body">
        <div className="modal-header">
          <div>
            <h2 id="download-dialog-title">Download sample data</h2>
          </div>
          <button
            type="button"
            className="modal-close"
            onClick={onClose}
            aria-label="Close download dialog"
          >
            ×
          </button>
        </div>

        <p className="modal-description">
          Download a ZIP archive containing the optical data and provenance for
          the selected samples. A <code>README.md</code> with the source
          details and a link to this comparison is included.
        </p>

        <ul className="download-list">
          {selected.map((sample) => {
            const files = sampleDataFiles(sample);
            return (
              <li key={sample.summary.id}>
                <i
                  className="color-dot"
                  style={{ backgroundColor: sample.color }}
                  aria-hidden="true"
                />
                <div className="download-list-main">
                  <strong>{sample.summary.id}</strong>
                  <small>{formatFormula(sample.summary.material)}</small>
                </div>
                <div className="download-list-files">
                  {files.length > 0 ? (
                    files.map((file) => <code key={file.name}>{file.name}</code>)
                  ) : (
                    <span>No phase data</span>
                  )}
                </div>
              </li>
            );
          })}
        </ul>

        {error && (
          <p className="modal-feedback is-error" role="alert">
            {error}
          </p>
        )}

        <div className="download-actions">
          <button
            type="button"
            className="modal-action-button"
            onClick={handleDownload}
          >
            Download Samples
          </button>
        </div>
      </div>
    </dialog>
  );
}
