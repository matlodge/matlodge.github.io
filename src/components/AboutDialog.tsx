import { useEffect, useRef } from "react";

interface AboutDialogProps {
  repoUrl: string;
  onClose: () => void;
}

const SITE_URL = "https://matlodge.github.io";
const CONTACT_EMAIL = "gvelay@unican.es";
const APACHE_LICENSE_URL = "https://www.apache.org/licenses/LICENSE-2.0.txt";

export function AboutDialog({ repoUrl, onClose }: AboutDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const accessedOn = new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(new Date());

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

  return (
    <dialog
      ref={dialogRef}
      className="modal-dialog about-dialog"
      aria-labelledby="about-dialog-title"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="modal-body about-body">
        <div className="modal-header about-header">
          <div>
            <h2 id="about-dialog-title">About Matlodge</h2>
          </div>
          <button
            type="button"
            className="modal-close"
            onClick={onClose}
            aria-label="Close about dialog"
          >
            ×
          </button>
        </div>

        <div className="about-content">
          <p>
            Welcome to Matlodge, a browser-based explorer for the optical
            properties of phase-change materials.
          </p>
          <p>
            Matlodge is a curated compilation of published refractive-index data
            of phase-change materials. It includes the refractive index{" "}
            <em>n</em> and extinction coefficient <em>k</em> of amorphous and
            crystalline phases, together with the sample metadata needed to
            interpret them: deposition method, film thickness, capping layer,
            measurement method, fitting model and the source publication. Its aim
            is to facilitate comparing data from different papers: add one or
            more samples to the comparison and Matlodge plots <em>n</em>,{" "}
            <em>k</em>, and the phase contrast <em>Δn</em> and <em>Δk</em> on a
            common wavelength (or photon-energy) axis.
          </p>
          <p>
            This comprehensive database of optical constants was initiated and
            has been maintained by Yael Gutiérrez and Alfonso de la Vega since
            2026.
          </p>

          <h3>Where the data come from</h3>
          <p>
            Every record points back to its source. For each sample, Matlodge
            lists the publication (title, DOI link, first author and year) and
            how the records were obtained:
          </p>
          <ul>
            <li>
              <strong>repository</strong>: data archived in a public repository;
            </li>
            <li>
              <strong>from author</strong>: data supplied directly by the
              authors;
            </li>
            <li>
              <strong>generated from model</strong>: values computed from the
              dispersion model reported in the paper;
            </li>
            <li>
              <strong>digitized</strong>: values extracted from published
              figures when no numerical tables existed.
            </li>
          </ul>
          <p>
            Digitization is the least accurate of these, especially where{" "}
            <em>k</em> approaches zero. In the spectral regions where <em>k</em>{" "}
            approaches zero, a small offset changes <em>k</em> by a large
            relative amount. Records based on digitized data are labelled as
            such, and we are actively working on replacing them with the real
            data.
          </p>

          <h3>Resources</h3>
          <p>
            This website is hosted using GitHub Pages, so any change (e.g. new
            features, new samples) that is included in the main branch of the
            associated GitHub repository is automatically visible in the web
            explorer. You can access the{" "}
            <a href={repoUrl} target="_blank" rel="noreferrer">
              GitHub repository
            </a>{" "}
            for more direct access to the sample data.
          </p>

          <h3>License</h3>
          <p>
            Matlodge's source code is released under the{" "}
            <a href={APACHE_LICENSE_URL} target="_blank" rel="noreferrer">
              Apache license
            </a>
            . Samples' data remain attributable to their original authors: each
            record cites and links the source publication by DOI. If you are a
            rights holder and would prefer a record not to be redistributed,
            contact us and we will remove it.
          </p>

          <h3>Cite Matlodge</h3>
          <p className="about-citation">
            Website: “Matlodge: optical properties of phase-change materials,”{" "}
            <a href={SITE_URL} target="_blank" rel="noreferrer">
              {SITE_URL}
            </a>
            . Accessed on {accessedOn}.
          </p>
          <pre className="about-bibtex">
            {`@misc{matlodge,
  title        = {Matlodge: optical properties of phase-change materials},
  author       = {Gutiérrez, Yael and de la Vega, Alfonso},
  year         = {2026},
  howpublished = {\\url{${SITE_URL}}},
  note         = {Accessed on ${accessedOn}}
}`}
          </pre>
          <p>
            Please also cite the original publications of the data you use; each
            sample card gives the DOI.
          </p>

          <h3>Contribute data</h3>
          <p>
            Corrections, additional datasets and missing publications are
            welcome:
          </p>
          <ul>
            <li>
              <strong>Any format</strong>: e-mail the data or a link to the
              publication to{" "}
              <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>.
            </li>
            <li>
              <strong>Preferred format</strong>: one tab- or comma-separated
              file per phase with columns <code>lambda_nm</code>,{" "}
              <code>n</code>, <code>k</code> (one row per wavelength, ascending)
              plus the sample metadata: composition, deposition method, film
              thickness, substrate, capping layer and thickness, measurement
              method and dispersion model. A reference to the source publication
              is required.
            </li>
          </ul>

          <h3>Funding</h3>
          <p>
            Proyecto PID2025-169188NA-I00 financiado por
            MICIU/AEI/10.13039/501100011033
          </p>

          <h3>Disclaimer</h3>
          <p>
            No guarantee of accuracy. Matlodge is a compilation of third-party
            data, some of it digitized from published figures. Use it at your own
            risk.
          </p>

          <h3>About the name Matlodge</h3>
          <p>
            Without many spoilers, the name of this project comes from the Twin
            Peaks TV series, where there is a “duality of lodges”, just as there
            is a duality of phases in a phase-change material.
          </p>
        </div>
      </div>
    </dialog>
  );
}
