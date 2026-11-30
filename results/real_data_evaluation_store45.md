# FreshTrack model on real data (Corporacion Favorita, Kaggle)

Run: 2026-11-30T02:56:43+00:00

## Data

- Source: https://www.kaggle.com/competitions/store-sales-time-series-forecasting/data
- File: `train.csv`, 3,000,888 rows, SHA-256 `99a1b7f4241821df10fa71f23abdd71c634f71f901e3cab1400c0f0c583f862c`
- Subset: store 45 (Quito), families DAIRY, BREAD/BAKERY, PRODUCE, EGGS, MEATS, POULTRY, SEAFOOD, DELI
- Period: 2014-01-01 to 2017-08-15, 10,584 rows, 0.55% zero-sales rows (store closed)
- Subset file: `..\backend\data\real\favorita_store45_perishables.csv`, SHA-256 `f5b1654ee615fc6c961307ba904679980dd225093465b605846deede3838ad03`

## Hold-out test (data the model never saw during training)

Train 2014-01-29 to 2017-06-16 (9,880 rows); test 2017-06-17 to 2017-08-15 (480 rows).

| Forecast | MAE | RMSE | WAPE (%) |
| --- | --- | --- | --- |
| Naive: same day last week | 219.578 | 399.862 | 12.4 |
| 7-day moving average | 391.014 | 663.896 | 22.09 |
| FreshTrack model, promotions and holidays known | 156.979 | 277.843 | 8.87 |
| FreshTrack model as served (promotions and holidays unknown) | 156.912 | 285.419 | 8.86 |

Error on the training rows themselves: WAPE 10.63% (test WAPE 8.87%).

## Per family (as served)

| Family | WAPE (%) |
| --- | --- |
| PRODUCE | 7.15 |
| DAIRY | 8.41 |
| BREAD/BAKERY | 9.51 |
| POULTRY | 10.24 |
| EGGS | 11.48 |
| DELI | 12.02 |
| MEATS | 13.01 |
| SEAFOOD | 21.79 |

## Rolling backtest (model retrained before each test window)

| Test window | Model WAPE (%) | Naive WAPE (%) | 7-day MA WAPE (%) |
| --- | --- | --- | --- |
| 2017-04-26 to 2017-05-23 | 11.57 | 18.51 | 25.32 |
| 2017-05-24 to 2017-06-20 | 12.22 | 14.46 | 25.31 |
| 2017-06-21 to 2017-07-18 | 8.32 | 13.3 | 25.18 |
| 2017-07-19 to 2017-08-15 | 8.4 | 10.3 | 19.5 |
