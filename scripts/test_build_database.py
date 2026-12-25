import sqlite3
import tempfile
import unittest
from pathlib import Path

import build_database as db

N_SAMPLES = 85

class MetadataParsingTests(unittest.TestCase):
    def test_capping_layer(self):
        self.assertEqual(
            db.parse_capping_layer("10 nm ITO"),
            {"material": "ITO", "thickness": "10 nm"},
        )
        self.assertIsNone(db.parse_capping_layer("none"))
        self.assertEqual(
            db.parse_capping_layer("100-atomic-layer Al2O3 film"),
            {
                "material": "Al2O3",
                "thickness": "100-atomic-layer Al2O3 film",
            },
        )

    def test_doi_normalization(self):
        self.assertEqual(
            db.normalize_doi("dx.doi.org/10.1021/cm301809g"),
            "10.1021/cm301809g",
        )
        self.assertEqual(
            db.normalize_doi("https://doi.org/10.1000/example"),
            "10.1000/example",
        )

    def test_boolean_and_sample_id(self):
        self.assertEqual(db.parse_bool("available"), 1)
        self.assertEqual(db.parse_bool("avialable"), 1)
        self.assertIsNone(db.parse_bool("not specified"))
        self.assertEqual(db.parse_sample_id("Sb2S3_12"), ("Sb2S3", "12"))
        self.assertEqual(db.parse_sample_id("Ge2.5SnSb2Te2.5Se4_1"), (
            "Ge2.5SnSb2Te2.5Se4",
            "1",
        ))
        self.assertEqual(db.parse_sample_id("Sb2S3_12a"), ("Sb2S3", "12a"))
        self.assertEqual(db.parse_sample_id("Sb2S3_12b"), ("Sb2S3", "12b"))
        self.assertIsNone(db.parse_sample_id("Sb2S3_12ab"))
        self.assertIsNone(db.parse_sample_id("Sb2S3_12!"))


class CurrentDataBuildTests(unittest.TestCase):
    def test_current_data_produces_expected_database(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "matlodge.sqlite"
            report = Path(directory) / "db-report.json"
            result = db.build(db.DEFAULT_DATA_DIR, output, report)
            self.assertTrue(output.exists())
            self.assertGreater(result["samples"], 0)
            self.assertGreaterEqual(result["datasets"], result["samples"])
            self.assertGreater(result["points"], 0)
            # Ambiguous thicknesses must keep their rows and optical data.
            self.assertEqual(result["skippedMetadata"], [])
            self.assertEqual(result["skippedFiles"], [])
            self.assertEqual(result["samples"], N_SAMPLES)
            self.assertEqual(result["datasets"], N_SAMPLES * 2)

            with sqlite3.connect(output) as connection:
                stored = connection.execute(
                    "SELECT pcm_thickness FROM sample WHERE sample_id = 'Sb2S3_2'"
                ).fetchone()
                stored_numeric = connection.execute(
                    "SELECT pcm_thickness FROM sample WHERE sample_id = 'Sb2S3_1'"
                ).fetchone()
                capping = connection.execute(
                    "SELECT material, thickness FROM capping_layer WHERE sample_id = 'Sb2S3_1'"
                ).fetchone()
                sample_methods = connection.execute(
                    """
                    SELECT em.code, mm.name, fm.name, s.has_fitting_parameters
                    FROM sample s
                    JOIN extraction_method em ON em.id = s.extraction_method_id
                    LEFT JOIN measurement_method mm ON mm.id = s.measurement_method_id
                    LEFT JOIN fitting_model fm ON fm.id = s.fitting_model_id
                    WHERE s.sample_id = 'Sb2S3_2'
                    """
                ).fetchone()
                dataset_columns = [
                    row[1]
                    for row in connection.execute(
                        "PRAGMA table_info(refractive_index_dataset)"
                    )
                ]
                points = connection.execute(
                    """
                    SELECT COUNT(*)
                    FROM optical_data_point o
                    JOIN refractive_index_dataset d ON d.id = o.dataset_id
                    WHERE d.sample_id = 'Sb2S3_2'
                    """
                ).fetchone()
                source = connection.execute(
                    "SELECT first_author, publication_year FROM source WHERE doi = '10.1002/adom.202002049'"
                ).fetchone()
                sample_ids = connection.execute(
                    """
                    SELECT sample_id
                    FROM sample
                    WHERE sample_id IN ('Sb2S3_4a', 'Sb2S3_4b', 'Sb2S3_12a', 'Sb2S3_12b')
                    ORDER BY sample_id
                    """
                ).fetchall()
                phases = connection.execute(
                    """
                    SELECT s.sample_id, p.code
                    FROM sample s
                    JOIN refractive_index_dataset d ON d.sample_id = s.sample_id
                    JOIN phase p ON p.id = d.phase_id
                    WHERE s.sample_id IN ('Sb2S3_4a', 'Sb2S3_4b', 'Sb2S3_12a', 'Sb2S3_12b')
                    ORDER BY s.sample_id, p.code
                    """
                ).fetchall()
            self.assertEqual(stored, ("100 nm and 1 µm",))
            self.assertEqual(stored_numeric, ("100 nm",))
            self.assertEqual(capping, ("ITO", "10 nm"))
            self.assertEqual(
                sample_methods,
                ("FROM_AUTHOR", "Ellipsometry", "Tauc-Lorentz", None),
            )
            self.assertEqual(
                dataset_columns,
                ["id", "sample_id", "phase_id", "source_file"],
            )
            self.assertGreater(points[0], 0)
            self.assertEqual(source, ("Fang et al.", 2021))
            self.assertEqual(
                sample_ids,
                [
                    ("Sb2S3_12a",),
                    ("Sb2S3_12b",),
                    ("Sb2S3_4a",),
                    ("Sb2S3_4b",),
                ],
            )
            self.assertEqual(
                phases,
                [
                    ("Sb2S3_12a", "AMORPHOUS"),
                    ("Sb2S3_12a", "CRYSTALLINE"),
                    ("Sb2S3_12b", "AMORPHOUS"),
                    ("Sb2S3_12b", "CRYSTALLINE"),
                    ("Sb2S3_4a", "AMORPHOUS"),
                    ("Sb2S3_4a", "CRYSTALLINE"),
                    ("Sb2S3_4b", "AMORPHOUS"),
                    ("Sb2S3_4b", "CRYSTALLINE"),
                ],
            )


class OpticalFileParsingTests(unittest.TestCase):
    def test_headerless_valid_file(self):
        content = "400\t2.5\t0.1\n410\t2.6\t0.2\n"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "Sb2S3_1_m_amorph.txt"
            path.write_text(content, encoding="utf-8")
            dataset, warnings, _ = db.parse_optical_file(path)
        self.assertIsNotNone(dataset)
        self.assertEqual(dataset.sample_id, "Sb2S3_1")
        self.assertEqual(dataset.phase, "AMORPHOUS")
        self.assertEqual(dataset.lambda_nm, [400.0, 410.0])
        self.assertEqual(warnings, [])

    def test_deduplication(self):
        content = (
            "400\t2.5\t0.1\n"
            "400\t9.9\t9.9\n"
            "420\t2.7\t0.3\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "RuSbTe_1_cryst.txt"
            path.write_text(content, encoding="utf-8")
            dataset, warnings, _ = db.parse_optical_file(path)
        self.assertIsNotNone(dataset)
        self.assertEqual(dataset.sample_id, "RuSbTe_1")
        self.assertEqual(dataset.phase, "CRYSTALLINE")
        self.assertEqual(dataset.lambda_nm, [400.0, 420.0])
        self.assertEqual(dataset.n, [2.5, 2.7])
        self.assertEqual(dataset.duplicate_rows, 1)
        self.assertEqual(warnings, [])

    def test_invalid_tsv_is_rejected(self):
        for content in (
            "lambda\tn\tk\n400\t2.5\t0.1\n",
            "400\t2.5\t0.1\n410\tNaN\t0.2\n",
        ):
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "RuSbTe_1_cryst.txt"
                path.write_text(content, encoding="utf-8")
                dataset, warnings, stats = db.parse_optical_file(path)
            self.assertIsNone(dataset)
            self.assertTrue(
                any("not a real number" in warning for warning in warnings)
            )
            self.assertIn("validationErrors", stats)


if __name__ == "__main__":
    unittest.main()
