# `data` folder structure

The metadata of each sample is stored in `pcms.csv` at the root of this folder. The structure of that CSV file is specified and validated using a Frictionless Data Package specification (`datapackage.json`).

Each sample data is composed of two tab-separated files with `.txt` extension, one for the crystaline data and the other for the amorphous data. These files are named using the patterns `<sample_id>_m_cryst.txt` and `<sample_id>_m_amorph.txt` respectively. Again, these files are stored at the root of the `data` folder.

In those cases where data was obtained by request to the authors, the provided data is stored unmodified under the `raw` folder. Several samples can originate from the same source, so samples in the `raw` folder are organized by doi (sanitized as folder name by replacing `/` with `_`).

The repository folder `scripts/data_processing` contains the different scripts that were used to process the raw data into the two `.txt` files for its inclusion in the Matlodge database.
