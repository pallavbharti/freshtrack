# FreshTrack model on real data (Corporacion Favorita, Kaggle)

Run: 2026-11-30T02:56:03+00:00

## Data

- Source: https://www.kaggle.com/competitions/store-sales-time-series-forecasting/data
- File: `train.csv`, 3,000,888 rows, SHA-256 `99a1b7f4241821df10fa71f23abdd71c634f71f901e3cab1400c0f0c583f862c`
- Subset: store 44 (Quito), families DAIRY, BREAD/BAKERY, PRODUCE, EGGS, MEATS, POULTRY, SEAFOOD, DELI
- Period: 2014-01-01 to 2017-08-15, 10,584 rows, 0.54% zero-sales rows (store closed)
- Subset file: `backend/data/real/favorita_store44_perishables.csv`, SHA-256 `f66dd778e2419297152b64cce05401788fda09aab0936b91d02dde6a836f6eee`

## Hold-out test (data the model never saw during training)

Train 2014-01-29 to 2017-06-16 (9,880 rows); test 2017-06-17 to 2017-08-15 (480 rows).

| Forecast | MAE | RMSE | WAPE (%) |
| --- | --- | --- | --- |
| Naive: same day last week | 226.738 | 464.206 | 10.15 |
| 7-day moving average | 500.167 | 945.564 | 22.39 |
| FreshTrack model, promotions and holidays known | 186.225 | 379.404 | 8.33 |
| FreshTrack model as served (promotions and holidays unknown) | 186.336 | 380.57 | 8.34 |

Error on the training rows themselves: WAPE 10.1% (test WAPE 8.33%).

## Per family (as served)

| Family | WAPE (%) |
| --- | --- |
| DAIRY | 7.26 |
| PRODUCE | 7.32 |
| BREAD/BAKERY | 8.32 |
| EGGS | 10.57 |
| POULTRY | 10.86 |
| DELI | 11.17 |
| MEATS | 12.31 |
| SEAFOOD | 35.7 |

## Rolling backtest (model retrained before each test window)

| Test window | Model WAPE (%) | Naive WAPE (%) | 7-day MA WAPE (%) |
| --- | --- | --- | --- |
| 2017-04-26 to 2017-05-23 | 11.3 | 16.95 | 26.07 |
| 2017-05-24 to 2017-06-20 | 10.16 | 12.45 | 23.53 |
| 2017-06-21 to 2017-07-18 | 7.62 | 10.0 | 24.8 |
| 2017-07-19 to 2017-08-15 | 8.27 | 9.33 | 20.22 |
