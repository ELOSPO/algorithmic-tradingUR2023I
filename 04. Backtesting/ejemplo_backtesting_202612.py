import pandas as pd
from backtesting import Backtest, Strategy
from Easy_Trading import Basic_funcs
import MetaTrader5 as mt5

class estrategia_simple(Strategy):

    def init(self):
        self.precios_cierre = self.data.Close

    def next(self):
        if self.data.Close[-1] > self.data.Open[-1]:
            self.position.close()
            self.buy()
        elif self.data.Close[-1] < self.data.Open[-1] :
            self.position.close()
            self.sell()


nombre = 67106046
clave = 'Sebas.123'
servidor = 'RoboForex-ECN'
path = r'C:\Program Files\RoboForex - MetaTrader 5\terminal64.exe'

bfs = Basic_funcs(nombre,clave,servidor,path)

data = bfs.get_data_for_bt(mt5.TIMEFRAME_M1, 'EURUSD', 9999)


bt1 = Backtest(data, estrategia_simple, cash=10000, exclusive_orders=True)
results_bt1 = bt1.run()
bt1.plot()

df_trades = results_bt1._trades
df_trades.to_excel('resultados_backtesting.xlsx', index=False)

# -------------------------------------------------------------------------------- #
#                                       Estrategia RSi                             #
# -------------------------------------------------------------------------------- #

import pandas_ta_classic as ta

class estrategia_simple_rsi(Strategy):

    def init(self):
        self.rsi = self.I(ta.rsi, pd.Series(self.data.Close),14)     

    def next(self):
        if len(self.data.Close) >= 14:
            if self.rsi[-1] < 30:
                self.buy()
            elif self.rsi[-1] > 70:
                self.sell()
            elif (self.rsi[-1] > 45) and (self.rsi[-1] < 55):
                self.position.close()

data = bfs.get_data_for_bt(mt5.TIMEFRAME_M1, 'EURUSD', 9999)


bt2 = Backtest(data, estrategia_simple_rsi, cash=10000, exclusive_orders=True)
results_bt2 = bt2.run()
bt2.plot()


# --------------------------------------------------------------------- #
#                          Optimización                                 #
# --------------------------------------------------------------------- #

class estrategia_simple_rsi_opt(Strategy):

    rsi_period = 14
    rsi_overbought = 70
    rsi_oversold = 30

    def init(self):
        self.rsi = self.I(ta.rsi, pd.Series(self.data.Close), self.rsi_period)     

    def next(self):
        if len(self.data.Close) >= self.rsi_period:
            if self.rsi[-1] < self.rsi_oversold:
                self.buy()
            elif self.rsi[-1] > self.rsi_overbought:
                self.sell()
            elif (self.rsi[-1] > 45) and (self.rsi[-1] < 55):
                self.position.close()

bt3 = Backtest(data, estrategia_simple_rsi_opt, cash=10000, exclusive_orders=True)
results_bt3, hm = bt3.optimize(rsi_period = [14, 17,21,28,31,35],
                               rsi_overbought = [65, 70 , 75, 80],
                               rsi_oversold = [35,30, 25, 20],
                                 maximize='Return [%]',
                                 return_heatmap=True)

# --------------------------------------------------------------------- #
#                          Optimización Train & Test                    #
# --------------------------------------------------------------------- #

data_train = bfs.get_data_from_dates(2026,10,1,2026,10,31,'EURUSD',mt5.TIMEFRAME_M1,True)
data_test1 = bfs.get_data_from_dates(2026,11,1,2026,11,7,'EURUSD',mt5.TIMEFRAME_M1,True)
data_test2 = bfs.get_data_from_dates(2026,11,8,2026,11,14,'EURUSD',mt5.TIMEFRAME_M1,True)
data_test3 = bfs.get_data_from_dates(2026,11,15,2026,11,21,'EURUSD',mt5.TIMEFRAME_M1,True)
data_test4 = bfs.get_data_from_dates(2026,11,22,2026,11,28,'EURUSD',mt5.TIMEFRAME_M1,True)
data_test5 = bfs.get_data_from_dates(2026,11,29,2026,12,9,'EURUSD',mt5.TIMEFRAME_M1,True)

bt3 = Backtest(data_train, estrategia_simple_rsi_opt, cash=10000, exclusive_orders=True)
results_bt3, hm = bt3.optimize(rsi_period = [14, 17,21,28,31,35],
                               rsi_overbought = [65, 70 , 75, 80],
                               rsi_oversold = [35,30, 25, 20],
                                 maximize='Return [%]',
                                 return_heatmap=True)

lista_retornos = []
lista_datos = [data_test1, data_test2, data_test3, data_test4, data_test5]

# (28, 70, 25) -> 0.6822115999998641
# (35, 80, 20) -> 0.4184660999999687 -> 0.10461652499999217

estrategia_simple_rsi_opt.rsi_period = 35
estrategia_simple_rsi_opt.rsi_overbought = 80
estrategia_simple_rsi_opt.rsi_oversold = 20

for set_datos in lista_datos:
    bt_test = Backtest(set_datos, estrategia_simple_rsi_opt, cash=10000, exclusive_orders=True)
    results_test = bt_test.run()
    lista_retornos.append(results_test['Return [%]'])

pd.Series(lista_retornos).mean()
pd.Series(lista_retornos).std()