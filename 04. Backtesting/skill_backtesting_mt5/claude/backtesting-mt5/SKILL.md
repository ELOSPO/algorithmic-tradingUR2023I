---
name: backtesting-mt5
description: >
  Construye, ejecuta, optimiza y valida backtests de estrategias de trading con la librería
  backtesting.py usando datos históricos descargados de MetaTrader 5 a través de la clase
  `Basic_funcs` (Easy_Trading.py). Usar SIEMPRE que el usuario pida: backtestear una estrategia,
  probar un bot antes de ponerlo en real, optimizar parámetros (RSI, EMA, SMA, Keltner, SL/TP),
  hacer train/test o walk-forward por meses, comparar Sharpe/Sortino/Win Rate/Profit Factor,
  calcular Kelly o tamaño de posición a partir de un backtest, o convertir un bot productivo de
  MT5 en una clase `Strategy`. También cuando mencione "backtesting.py", "Backtest(",
  "bt.optimize", "get_data_for_bt", "get_data_from_dates" o "for_bt=True".
---

# Backtesting con MetaTrader 5 + backtesting.py

Flujo estándar del curso (carpeta `04. Backtesting`):

1. Conectar a MT5 con `Basic_funcs` y descargar velas en formato backtesting.
2. Escribir la estrategia como clase que hereda de `Strategy` (`init` + `next`).
3. `Backtest(...).run()` → leer métricas → `plot()`.
4. Parametrizar la clase y `optimize()` sobre un set de **train**.
5. Validar fuera de muestra en varios meses de **test** y analizar la distribución de métricas.
6. Pasar Win Rate / Profit Factor a Kelly y a tamaño de lote.
7. (Opcional) Traducir la lógica al bot productivo con `Basic_funcs`.

Para ejemplos completos (RSI, RSI+SMA, Keltner, SL/TP en puntos, contratendencia EMA200,
heatmap 3D, Kelly Monte Carlo) leer `reference.md` en esta misma carpeta.

---

## 1. Conexión y datos

```python
import os
import numpy as np
import pandas as pd
import MetaTrader5 as mt5
import pandas_ta as ta              # o: import pandas_ta_classic as ta
from backtesting import Backtest, Strategy
from Easy_Trading import Basic_funcs

nombre   = int(os.environ["MT5_LOGIN"])
clave    = os.environ["MT5_PASSWORD"]
servidor = os.environ.get("MT5_SERVER", "RoboForex-ECN")
path     = os.environ.get("MT5_PATH", r"C:\Program Files\RoboForex - MetaTrader 5\terminal64.exe")

bfs = Basic_funcs(nombre, clave, servidor, path)   # hace mt5.initialize(...)
```

**Nunca** escribas login/contraseña reales en el código generado: usa variables de entorno o
placeholders (`'TU_CLAVE'`). Si el usuario pega credenciales, no las repitas.

Dos formas de traer datos (ambas devuelven índice `time` y columnas
`Open, High, Low, Close, Volume, OpenInterest`, que es lo que exige backtesting.py):

| Método | Uso |
|---|---|
| `bfs.get_data_for_bt(timeframe, symbol, cantidad)` | Últimas N velas. Ojo: el orden es **timeframe primero**. |
| `bfs.get_data_from_dates(y0, m0, d0, y1, m1, d1, symbol, timeframe, for_bt=True)` | Rango de fechas. Sin `for_bt=True` devuelve columnas en minúscula de MT5 y **no sirve** para `Backtest`. |

```python
data = bfs.get_data_for_bt(mt5.TIMEFRAME_H1, 'EURUSD', 5000)
data = bfs.get_data_from_dates(2024,1,1, 2024,12,31, 'EURUSD', mt5.TIMEFRAME_H1, True)
```

Timeframes: `mt5.TIMEFRAME_M1, M5, M15, M30, H1, H4, D1`. El símbolo debe existir y estar
visible en el Market Watch del bróker (p. ej. `WTI`, `XAUUSD`, `GBPUSD`).
Si `rates` sale vacío/None: terminal cerrado, símbolo mal escrito o rango sin historial.

---

## 2. Plantilla de estrategia

```python
class EstrategiaRSI(Strategy):
    # Parámetros como atributos de CLASE → optimizables
    rsi_period = 14
    lim_sup    = 70
    lim_inf    = 30
    salida_inf = 45
    salida_sup = 55

    def init(self):
        # Todo indicador va dentro de self.I(...) para que se alinee vela a vela y se grafique
        self.rsi = self.I(ta.rsi, pd.Series(self.data.Close), self.rsi_period)

    def next(self):
        if len(self.data.Close) < self.rsi_period or np.isnan(self.rsi[-1]):
            return                                   # calentamiento del indicador
        r = self.rsi[-1]                             # SIEMPRE [-1] para el valor actual
        if r > self.lim_sup and not self.position.is_short:
            self.sell()
        elif r < self.lim_inf and not self.position.is_long:
            self.buy()
        elif self.salida_inf < r < self.salida_sup:
            self.position.close()
```

Reglas clave de la API (backtesting.py):

- `self.data.Close[-1]` = vela actual, `[-2]` = anterior. Valida `len(self.data) >= n` antes de usar `[-n]`.
- Indicadores de pandas_ta: envolver la serie en `pd.Series(self.data.Close)`. Para varios
  inputs: `self.I(ta.kc, pd.Series(self.data.High), pd.Series(self.data.Low), pd.Series(self.data.Close), n)`.
  Indicadores multi-columna (KC, BBands, MACD) devuelven una matriz: `self.kc[0]` = banda inferior,
  `self.kc[1]` = media, `self.kc[2]` = superior (verificar el orden con `ta.kc(...).columns`).
- Compara siempre escalares: `self.sma_25[-1] >= self.sma_100[-1]` (no contra el array entero).
- Posición: `self.position.is_long`, `.is_short`, `bool(self.position)`, `self.position.close()`.
- Órdenes: `self.buy(size=..., sl=..., tp=..., limit=..., stop=...)` y `self.sell(...)`.
  - `sl`/`tp` son **precios absolutos**. En una compra `sl < precio < tp`; en una venta al revés.
    Si quedan del lado equivocado backtesting.py lanza `ValueError`.
  - `size`: **no son lotes de MT5**. `0 < size < 1` = fracción del equity; `size >= 1` = número
    entero de unidades. `size=0.01` significa 1 % del capital, no 0.01 lotes.
- `exclusive_orders=True` cierra la posición previa al abrir una nueva (equivale a "1 trade a la vez").

SL/TP en puntos del símbolo (se inyecta el `point` de MT5 como atributo de clase):

```python
EstrategiaSLTP.points = mt5.symbol_info('EURUSD').point
# dentro de next():
tp = self.data.Close[-1] + self.pips_tp * self.points
sl = self.data.Close[-1] - self.pips_tp * self.points / self.factor_sl_tp
self.buy(sl=sl, tp=tp)
```

SL porcentual: `self.buy(sl=precio*(1-self.sl_pct))` / `self.sell(sl=precio*(1+self.sl_pct))`.

---

## 3. Ejecutar y leer resultados

```python
bt = Backtest(data, EstrategiaRSI, cash=10_000, commission=0.0002,
              exclusive_orders=True)          # margin=1/leverage si se quiere apalancar
stats = bt.run()
print(stats)
bt.plot()                                     # abre HTML en el navegador
trades = stats['_trades']                     # DataFrame trade a trade
equity = stats['_equity_curve']
```

- Si el precio por unidad es mayor que `cash` (oro, índices, BTC) las órdenes no se ejecutan →
  subir `cash`, usar `margin`, o `from backtesting.lib import FractionalBacktest`.
- Incluir siempre costos (`commission` y, en versiones recientes, `spread`). Sin costos los
  resultados en M1–M15 son irreales.
- Comparar contra `stats['Buy & Hold Return [%]']`.

Métricas que usa el curso (claves exactas de `stats`):
`'Return [%]'`, `'Buy & Hold Return [%]'`, `'Sharpe Ratio'`, `'Sortino Ratio'`, `'Calmar Ratio'`,
`'Max. Drawdown [%]'`, `'# Trades'`, `'Win Rate [%]'`, `'Profit Factor'`, `'Expectancy [%]'`, `'SQN'`.

---

## 4. Optimización

```python
stats_opt, hm = bt.optimize(
    rsi_period=[8, 10, 12, 14, 21],
    lim_sup=range(60, 85, 5),
    lim_inf=range(15, 40, 5),
    maximize='Sortino Ratio',             # o 'Sharpe Ratio', 'Calmar Ratio', 'Win Rate [%]', 'SQN'
    constraint=lambda p: p.lim_inf < p.lim_sup,
    return_heatmap=True)
print(stats_opt._strategy)                # mejores parámetros
print(hm.sort_values(ascending=False).head(10))
```

- Los nombres de los kwargs deben coincidir con los atributos de clase.
- Evitar `maximize='Win Rate [%]'` solo: premia estrategias con pocos trades. Preferir Sortino/
  Calmar/SQN y exigir un mínimo de trades:
  `maximize=lambda s: s['Sortino Ratio'] if s['# Trades'] >= 30 else -np.inf`.
- Rejillas grandes explotan combinatoriamente; usar `max_tries=200` o `method='sambo'`.
- Visualizar: `from backtesting.lib import plot_heatmaps; plot_heatmaps(hm, agg='mean')`,
  o scatter 3D con plotly (ver `reference.md`).

---

## 5. Validación train / test (el paso más importante)

Optimizar en un período y medir en **meses posteriores no vistos**:

```python
SYMBOL, TF = 'XAUUSD', mt5.TIMEFRAME_M30
train = bfs.get_data_from_dates(2024,1,1, 2024,12,31, SYMBOL, TF, True)

import calendar
def mes(y, m):
    return bfs.get_data_from_dates(y, m, 1, y, m, calendar.monthrange(y, m)[1], SYMBOL, TF, True)

tests = [mes(2025, m) for m in range(1, 13)]

_, hm = Backtest(train, Estrategia, cash=10_000, commission=0.0002,
                 exclusive_orders=True).optimize(..., return_heatmap=True)
best = hm.idxmax()                                   # tupla en el orden de los kwargs
for k, v in zip(hm.index.names, best):
    setattr(Estrategia, k, v)                         # fijar parámetros óptimos

filas = []
for d in tests:
    s = Backtest(d, Estrategia, cash=10_000, commission=0.0002, exclusive_orders=True).run()
    filas.append({k: s[k] for k in ['Return [%]', 'Buy & Hold Return [%]', 'Sharpe Ratio',
                                    'Sortino Ratio', 'Win Rate [%]', 'Profit Factor', '# Trades']})
res = pd.DataFrame(filas, index=[d.index[0].strftime('%Y-%m') for d in tests])
print(res.describe())
```

Análisis recomendado sobre `res`:
- Histogramas con línea en la media (`ax = res['Sharpe Ratio'].hist(); ax.axvline(res['Sharpe Ratio'].mean(), color='red', ls='--')`).
- Prueba t de una muestra: ¿el Win Rate fuera de muestra es igual al de la optimización?
  `scipy.stats.ttest_1samp(res['Win Rate [%]'].dropna(), wr_optimo)` → p ≤ 0.05 = difieren (posible sobreajuste).
- Probabilidad empírica: `(res['Win Rate [%]'] >= 60).mean()`.
- `dropna()` antes de promediar: meses sin trades dan NaN en Sharpe/Win Rate/Profit Factor.

Reglas: el test **siempre posterior** al train (no mezclar meses anteriores), mismos costos,
mismo timeframe y símbolo. Si las métricas fuera de muestra caen mucho → sobreajuste.

---

## 6. Gestión de riesgo a partir del backtest

```python
wr = res['Win Rate [%]'].dropna().mean() / 100
pf = res['Profit Factor'].replace(np.inf, np.nan).dropna().mean()
f_kelly = bfs.kelly_criterion_pct_risk(wr, pf)   # (pf*wr - (1-wr)) / pf
f_uso = max(0.0, f_kelly) * 0.5                  # medio Kelly, nunca negativo
balance, profit, equity, free_margin = bfs.info_account()
lotes = bfs.calculate_position_size('EURUSD', equity, f_uso)
```

Si Kelly ≤ 0 la estrategia no tiene ventaja: no operar. Nota: la fórmula usa Profit Factor
como proxy del ratio ganancia/pérdida; es una aproximación del curso.

---

## 7. Del backtest al bot productivo

Misma lógica, pero con datos en minúscula de MT5 y órdenes reales:

```python
def bot_rsi(symbol, timeframe, vol=0.01):
    df = bfs.extract_data(symbol, timeframe, 500)
    rsi = ta.rsi(df['close'], 14).iloc[-2]          # última vela CERRADA
    pos = bfs.get_all_positions()
    if rsi > 70 and len(pos) == 0:   bfs.sell(symbol, vol, nom_bot='RSI')
    elif rsi < 30 and len(pos) == 0: bfs.buy(symbol, vol, nom_bot='RSI')
    elif 45 < rsi < 55 and len(pos) > 0: bfs.close_all_open_operations(pos)
```

Al convertir: el backtest decide al cierre de vela; en vivo usar `iloc[-2]` (vela cerrada) para
no operar sobre una vela en formación. Probar primero en cuenta demo.

---

## Checklist antes de entregar código

- [ ] Credenciales por variables de entorno / placeholders.
- [ ] `for_bt=True` en `get_data_from_dates`; orden de argumentos de `get_data_for_bt` correcto.
- [ ] Indicadores con `self.I(...)` y comparaciones con `[-1]`.
- [ ] Guardas de calentamiento (`len` y `np.isnan`).
- [ ] `sl`/`tp` como precios y del lado correcto; `size` entendido como fracción/unidades.
- [ ] `commission` incluida; `cash` suficiente para el precio del activo.
- [ ] Optimización en train, evaluación en meses de test posteriores, resumen con `describe()`.
- [ ] Explicar resultados al usuario en español: retorno vs Buy & Hold, drawdown, # trades,
      estabilidad fuera de muestra, y si hay indicios de sobreajuste.

## Errores frecuentes vistos en los ejemplos (corregirlos si aparecen)

- `print(stats_test[...])` antes de definir `stats_test` dentro del loop.
- Asignar dos veces el mismo parámetro (`lim_inf_rsi = 70` y luego `= 30`) y olvidar `lim_sup_rsi`.
- `self.sma_25[-1] >= self.sma_100` (falta `[-1]`).
- `self.prices_close[-1] - self.prices_open < 0` (falta `[-1]` en open).
- Incluir en el test meses **anteriores** al train.
- `ta.ema(pd.Series(close))` sin período cuando la clase define `ventana_ema` (el parámetro no se usa).
