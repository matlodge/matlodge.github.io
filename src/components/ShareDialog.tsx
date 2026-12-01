import { useEffect, useRef, useState } from "react";

interface ShareDialogProps {
  url: string;
  sampleCount: number;
  onClose: () => void;
}

type CopyState = "idle" | "copied" | "failed";

async function copyToClipboard(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Fall through to the legacy path below.
  }

  try {
    const textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.setAttribute("readonly", "");
    textarea.style.position = "fixed";
    textarea.style.top = "-1000px";
    textarea.style.opacity = "0";
    document.body.appendChild(textarea);
    textarea.focus();
    textarea.select();
    const copied = document.execCommand("copy");
    document.body.removeChild(textarea);
    return copied;
  } catch {
    return false;
  }
}

export function ShareDialog({ url, sampleCount, onClose }: ShareDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const urlInputRef = useRef<HTMLInputElement>(null);
  const [copyState, setCopyState] = useState<CopyState>("idle");

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (!dialog.open) dialog.showModal();

    const handleClose = () => onClose();
    dialog.addEventListener("close", handleClose);
    urlInputRef.current?.focus();
    urlInputRef.current?.select();

    return () => {
      dialog.removeEventListener("close", handleClose);
    };
  }, [onClose]);

  const handleCopy = async () => {
    const copied = await copyToClipboard(url);
    setCopyState(copied ? "copied" : "failed");
  };

  return (
    <dialog
      ref={dialogRef}
      className="share-dialog"
      aria-labelledby="share-dialog-title"
    >
      <div className="share-dialog-body">
        <div className="share-dialog-header">
          <div>
            <h2 id="share-dialog-title">Share this comparison</h2>
          </div>
          <button
            type="button"
            className="share-dialog-close"
            onClick={onClose}
            aria-label="Close share dialog"
          >
            ×
          </button>
        </div>

        <p className="share-dialog-description">
          {sampleCount > 0
            ? `Anyone with this link will open the same ${sampleCount} sample${
                sampleCount === 1 ? "" : "s"
              } in the comparison.`
            : "No samples are selected yet. Add samples to include them in the shared comparison."}
        </p>

        <div className="share-url-row">
          <input
            ref={urlInputRef}
            className="share-url-input"
            type="text"
            value={url}
            readOnly
            aria-label="Share URL"
            onFocus={(event) => event.currentTarget.select()}
          />
          <button
            type="button"
            className="share-copy-button"
            onClick={handleCopy}
          >
            {copyState === "copied" ? "Copied" : "Copy link"}
          </button>
        </div>

        <p
          className={
            copyState === "failed"
              ? "share-feedback is-error"
              : "share-feedback"
          }
          role="status"
          aria-live="polite"
        >
          {copyState === "copied" && "Link copied to the clipboard."}
          {copyState === "failed" &&
            "The clipboard is unavailable. Select the URL and copy it manually."}
        </p>
      </div>
    </dialog>
  );
}
