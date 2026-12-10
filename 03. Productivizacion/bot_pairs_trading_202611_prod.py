import pandas_ta_classic as ta
import pandas as pd
import MetaTrader5 as mt5
from Easy_Trading import Basic_funcs

nombre = 67106046
clave = 'Sebas.123'
servidor = 'RoboForex-ECN'
path = r'C:\Program Files\RoboForex - MetaTrader 5\terminal64.exe'

bfs = Basic_funcs(nombre,clave,servidor,path)

def bot_pairs_trading(par1, par2, timeframe,mult_desv, rango_inf_cierre,rango_superio_cierre):
    rates = mt5.copy_rates_from_pos(par1,timeframe,0,9999) # Traemos la tupla de datos de los últimos 9999 minutos del activo XAUUSD
    par_1 = pd.DataFrame(rates)
    par_1['time'] = pd.to_datetime(par_1['time'], unit = 's')
    par_1 = par_1[par_1['time'] > '2018-01-01']

    rates = mt5.copy_rates_from_pos(par2,timeframe,0,9999) # Traemos la tupla de datos de los últimos 9999 minutos del activo XAUUSD
    par_2 = pd.DataFrame(rates)
    par_2['time'] = pd.to_datetime(par_2['time'], unit = 's')
    par_2 = par_2[par_2['time'] > '2018-01-01']
    par_1 = par_1.set_index('time')
    par_2 = par_2.set_index('time')

    par_1['close_par_2'] = par_2['close']

    par_1['spread'] = par_1['close'] - par_1['close_par_2']

    media = par_1['spread'].mean()
    desviacion = par_1['spread'].std()
    lim_sup = media + mult_desv*desviacion
    lim_inf = media - mult_desv*desviacion
    df_trades_abiertos = bfs.get_all_positions()

    ultimo_spread = par_1['spread'].iloc[-1]

    if ultimo_spread > lim_sup:
        bfs.buy(par2,0.1,'SPR')
    elif ultimo_spread < lim_inf:
        bfs.buy(par1,0.1,'SPR')
    elif (ultimo_spread > rango_inf_cierre ) and (ultimo_spread < rango_superio_cierre) and len(df_trades_abiertos) > 0:
        bfs.close_all_open_operations(df_trades_abiertos)
    else:
        print('No se cumplen las condiciones para abrir o cerrar trades')
