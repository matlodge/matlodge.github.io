# `data` folder structure

The metadata of each sample is stored in `pcms.csv` at the root of this folder. The structure of that CSV file is specified and validated using a Frictionless Data Package specification (`datapackage.json`).

Each sample data is composed of two tab-separated files with `.txt` extension, one for the crystaline data and the other for the amorphous data. These files are named using the patterns `<sample_id>_m_cryst.txt` and `<sample_id>_m_amorph.txt` respectively. Again, these files are stored at the root of the `data` folder.

In those cases where data was obtained by request to the authors, the data provided by Matlodge is prepared via a reproducible process versioned in the [scripts/data_processing](../scripts/data_processing/) folder.
