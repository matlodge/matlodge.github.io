# Sources data processing

As several material samples can originate from the same source, the procesing of samples is organized by doi (sanitized as folder name by replacing `/` with `_`). Apart from data processing scripts, each doi folder contains a `raw` folder with the unmodified original data. It might also contain an `originally_digitized` folder if the initial samples in the database were digitized from their source article.

Check the scripts of each source folder to see how they were processed for their inclusion into Matlodge. If the real data is updating previously digitized data, then a comparison plot is usually done to check the differences.