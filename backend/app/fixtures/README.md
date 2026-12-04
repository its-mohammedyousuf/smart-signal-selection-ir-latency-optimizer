# Bundled reference dataset

`uci_dow_jones_index.data` is the Dow Jones Index dataset by Michael Brown,
obtained from the [UCI Machine Learning Repository](https://doi.org/10.24432/C5788V).
UCI lists the dataset under the [Creative Commons Attribution 4.0
International license](https://creativecommons.org/licenses/by/4.0/).

The application adapts this source by parsing its weekly OHLCV rows, deriving
1-period momentum, 4-period trend, and 1-period reversal forecasts from closing
prices, and calculating the next-observation return target. The original source
also includes later-week values; those columns are not used in forecast
construction.

The observations are historical (2011) and are included for education and
research demonstration, not investment decisions.
