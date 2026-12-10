# Referencia: estrategias de ejemplo (backtesting.py + MT5)

Todas asumen el bloque de conexión de `SKILL.md` (`bfs = Basic_funcs(...)`) y estos imports:

```python
import numpy as np, pandas as pd, MetaTrader5 as mt5, pandas_ta as ta
from backtesting import Backtest, Strategy
```

---

## A. Momentum de vela (la más simple)

Si la vela anterior cerró alcista → compra; si cerró bajista → venta.

```python
class VelaSimple(Strategy):
    def init(self):
        pass

    def next(self):
        if self.data.Close[-1] > self.data.Open[-1]:
            self.position.close(); self.buy()
        elif self.data.Close[-1] < self.data.Open[-1]:
            self.position.close(); self.sell()
```

Variante "N velas seguidas" (2 o 3 velas del mismo color):

```python
class NVelas(Strategy):
    n = 3
    def next(self):
        if len(self.data) < self.n:
            return
        deltas = [self.data.Close[-i] - self.data.Open[-i] for i in range(1, self.n + 1)]
        if all(d > 0 for d in deltas) and not self.position.is_long:
            self.position.close(); self.buy()
        elif all(d < 0 for d in deltas) and not self.position.is_short:
            self.position.close(); self.sell()
```

---

## B. RSI con filtro de tendencia SMA (optimizable)

```python
class RSI_SMA(Strategy):
    period_rsi = 14
    sma_corta  = 25
    sma_larga  = 100
    lim_sup    = 70
    lim_inf    = 30
    exit_inf   = 45
    exit_sup   = 55

    def init(self):
        c = pd.Series(self.data.Close)
        self.rsi   = self.I(ta.rsi, c, self.period_rsi)
        self.sma_c = self.I(ta.sma, c, self.sma_corta)
        self.sma_l = self.I(ta.sma, c, self.sma_larga)

    def next(self):
        if np.isnan(self.sma_l[-1]) or np.isnan(self.rsi[-1]):
            return
        r = self.rsi[-1]
        alcista = self.sma_c[-1] >= self.sma_l[-1]
        if r > self.lim_sup and alcista and not self.position.is_long:
            self.buy()
        elif r < self.lim_inf and not alcista and not self.position.is_short:
            self.sell()
        elif self.exit_inf < r < self.exit_sup:
            self.position.close()

data = bfs.get_data_from_dates(2025,1,1, 2025,12,31, 'XAUUSD', mt5.TIMEFRAME_M30, True)
bt = Backtest(data, RSI_SMA, cash=100_000, commission=0.0002, exclusive_orders=True)
stats, hm = bt.optimize(period_rsi=[8,10,12,14], sma_corta=[25,30,35], sma_larga=[100,150,175],
                        lim_sup=[70,75], lim_inf=[25,30],
                        constraint=lambda p: p.sma_corta < p.sma_larga,
                        maximize='Sortino Ratio', return_heatmap=True)
```

---

## C. RSI con SL/TP en puntos y relación riesgo/beneficio

```python
class RSI_SLTP(Strategy):
    rsi_period   = 14
    lim_sup      = 70
    lim_inf      = 30
    pips_tp      = 300      # en puntos del símbolo
    factor_sl_tp = 3        # SL = TP / factor
    points       = 0.00001  # se sobreescribe con mt5.symbol_info(symbol).point

    def init(self):
        self.rsi = self.I(ta.rsi, pd.Series(self.data.Close), self.rsi_period)

    def next(self):
        if np.isnan(self.rsi[-1]) or self.position:
            return
        p = self.data.Close[-1]
        dist_tp = self.pips_tp * self.points
        dist_sl = dist_tp / self.factor_sl_tp
        if self.rsi[-1] > self.lim_sup:
            self.sell(tp=p - dist_tp, sl=p + dist_sl)
        elif self.rsi[-1] < self.lim_inf:
            self.buy(tp=p + dist_tp, sl=p - dist_sl)

RSI_SLTP.points = mt5.symbol_info('EURUSD').point
```

---

## D. Ruptura de canal de Keltner con filtro EMA

```python
class Keltner(Strategy):
    ventana_k   = 20
    ventana_ema = 12
    tp_factor   = 3

    def init(self):
        h, l, c = (pd.Series(self.data.High), pd.Series(self.data.Low), pd.Series(self.data.Close))
        self.kc  = self.I(ta.kc, h, l, c, self.ventana_k)        # [0]=inferior [1]=media [2]=superior
        self.ema = self.I(ta.ema, c, self.ventana_ema)

    def next(self):
        if len(self.data) < max(self.ventana_k, self.ventana_ema) or self.position:
            return
        inf, sup = self.kc[0][-1], self.kc[2][-1]
        base, ancho = (sup + inf) / 2, sup - inf
        c, o = self.data.Close[-1], self.data.Open[-1]
        if c > sup and c > o and c > self.ema[-1]:
            self.buy(sl=base, tp=c + self.tp_factor * ancho)
        elif c < inf and c < o and c < self.ema[-1]:
            self.sell(sl=base, tp=c - self.tp_factor * ancho)
```

---

## E. Contratendencia EMA200 + RSI (réplica de bot productivo)

- Compra: precio < EMA200 y RSI < 30. Venta: precio > EMA200 y RSI > 70.
- Cierre dinámico cuando el precio cruza la EMA200. SL fijo porcentual.

```python
class Contratendencia(Strategy):
    rsi_period = 14
    ema_period = 200
    lim_sup    = 70
    lim_inf    = 30
    sl_pct     = 0.02

    def init(self):
        c = pd.Series(self.data.Close)
        self.ema = self.I(ta.ema, c, self.ema_period)
        self.rsi = self.I(ta.rsi, c, self.rsi_period)

    def next(self):
        p, e, r = self.data.Close[-1], self.ema[-1], self.rsi[-1]
        if np.isnan(e) or np.isnan(r):
            return
        if self.position.is_long and p >= e:
            self.position.close()
        elif self.position.is_short and p <= e:
            self.position.close()
        if not self.position:
            if p < e and r < self.lim_inf:
                self.buy(sl=p * (1 - self.sl_pct))
            elif p > e and r > self.lim_sup:
                self.sell(sl=p * (1 + self.sl_pct))
```

---

## F. Heatmap de optimización → scatter 3D (plotly)

```python
import plotly.graph_objects as go

hm_df = hm.reset_index()                  # columnas = nombres de parámetros + métrica
metric = hm.name                          # p. ej. 'Sortino Ratio'
fig = go.Figure(go.Scatter3d(
    x=hm_df['rsi_period'], y=hm_df['lim_sup'], z=hm_df[metric], mode='markers',
    marker=dict(size=6, color=hm_df[metric], colorscale='Viridis', opacity=0.9)))
fig.update_layout(scene=dict(xaxis_title='RSI Period', yaxis_title='Lim sup', zaxis_title=metric),
                  title=f'Parámetros vs {metric}', width=900, height=650)
fig.show()
```

Alternativa 2D: `from backtesting.lib import plot_heatmaps; plot_heatmaps(hm, agg='mean')`.

---

## G. Kelly: fórmula y simulación Monte Carlo del equity

```python
def kelly_fraction(win_rate, rr):
    return max((rr * win_rate - (1 - win_rate)) / rr, 0)

def simular(win_rate, rr, n_trades=100, capital=1000, n_sims=20, fraccion=1.0):
    f = kelly_fraction(win_rate, rr) * fraccion
    sims = []
    for _ in range(n_sims):
        eq = [capital]
        for _ in range(n_trades):
            apuesta = eq[-1] * f
            eq.append(eq[-1] + apuesta * rr if np.random.rand() < win_rate else eq[-1] - apuesta)
        sims.append(eq)
    return pd.DataFrame(sims).T, f

curvas, f = simular(0.55, 1.5, n_trades=200, n_sims=50, fraccion=0.5)
ax = curvas.plot(legend=False, alpha=0.5, title=f'Equity con {f:.1%} por trade')
```

---

## H. Tamaño de lote desde % de riesgo (Basic_funcs)

```python
balance, profit, equity, free_margin = bfs.info_account()
riesgo = bfs.kelly_criterion_pct_risk(0.55, 1.4)
lotes  = bfs.calculate_position_size('EURUSD', equity, max(riesgo, 0) * 0.5)
lotes  = max(lotes, mt5.symbol_info('EURUSD').volume_min)
```

---

## I. Backtest vectorizado sin librería (enfoque "raw")

Útil para estrategias de señal + SL/TP fijos cuando se quiere control total:
generar columna `signal` ('buy'/'sell'), calcular niveles SL/TP por fila, y para cada señal
buscar la primera vela futura donde `high`/`low` toca TP o SL; la que ocurra primero define
'winner'/'loser'. Reportar efectividad total, por largos y por cortos. Preferir backtesting.py
salvo que el usuario lo pida explícitamente (el enfoque raw ignora costos y tamaño de posición).
