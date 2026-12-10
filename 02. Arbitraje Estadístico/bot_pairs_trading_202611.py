import pandas_ta_classic as ta
import pandas as pd
import MetaTrader5 as mt5

nombre = 67106046
clave = 'Sebas.123'
servidor = 'RoboForex-ECN'
path = r'C:\Program Files\RoboForex - MetaTrader 5\terminal64.exe'

mt5.initialize(login = nombre, password = clave, server = servidor, path = path)


def enviar_trade_amercado(tipo_orden,simbolo,volumen,comentario,takeprofit = None, stoploss = None):
    trade = {'action':mt5.TRADE_ACTION_DEAL,
                       'type': tipo_orden,
                       'symbol': simbolo,
                       'volume': volumen,
                       'type_filling':mt5.ORDER_FILLING_FOK,
                       'comment': comentario,
                       'tp': takeprofit,
                       'sl': stoploss
                       }


    resultado = mt5.order_send(trade)
    return resultado

def enviar_trade_pendiente(tipo_orden,simbolo,volumen,comentario,precio):
    trade = {'action':mt5.TRADE_ACTION_PENDING,
                       'type': tipo_orden,
                       'symbol': simbolo,
                       'volume': volumen,
                       'type_filling':mt5.ORDER_FILLING_FOK,
                       'comment': comentario,
                       'price': precio}
    
    resultado = mt5.order_send(trade)
    return resultado

def traer_trades_abiertos():
    ops_abiertas = mt5.positions_get()
    try:
        df_posiciones = pd.DataFrame(list(ops_abiertas), columns=ops_abiertas[0]._asdict().keys())
    except Exception as e:
        print(f"Error occurred while creating DataFrame: {e}")
        df_posiciones = pd.DataFrame()
    return df_posiciones


def cerrar_trades(df_trades):
    cierre_dict = {'action':mt5.TRADE_ACTION_DEAL,
                   'type_filling':mt5.ORDER_FILLING_FOK}
    lista_trades_abiertos = df_trades['ticket'].to_list()
    for ticket in lista_trades_abiertos:
        print(ticket)
        cierre_dict['position'] = ticket
        df_temp = df_trades[df_trades['ticket'] == ticket]
        cierre_dict['symbol'] = df_temp['symbol'].iloc[-1]
        cierre_dict['volume'] = df_temp['volume'].iloc[-1]
        tipo_trade = df_temp['type'].iloc[-1]
        if tipo_trade == 0:
            cierre_dict['type'] = mt5.ORDER_TYPE_SELL
        else:
            cierre_dict['type'] = mt5.ORDER_TYPE_BUY
        mt5.order_send(cierre_dict)


rates = mt5.copy_rates_from_pos('BRENT',mt5.TIMEFRAME_D1,0,9999) # Traemos la tupla de datos de los últimos 9999 minutos del activo XAUUSD
par_1 = pd.DataFrame(rates)
par_1['time'] = pd.to_datetime(par_1['time'], unit = 's')
par_1 = par_1[par_1['time'] > '2018-01-01']

rates = mt5.copy_rates_from_pos('WTI',mt5.TIMEFRAME_D1,0,9999) # Traemos la tupla de datos de los últimos 9999 minutos del activo XAUUSD
par_2 = pd.DataFrame(rates)
par_2['time'] = pd.to_datetime(par_2['time'], unit = 's')
par_2 = par_2[par_2['time'] > '2018-01-01']
par_1 = par_1.set_index('time')
par_2 = par_2.set_index('time')

par_1['close_par_2'] = par_2['close']

par_1['spread'] = par_1['close'] - par_1['close_par_2']

par_1['spread'].plot()

par_1['close_par_2'].plot() #WTI Azul
par_1['close'].plot() #BRENT Naranja

par_1['spread'].hist(bins = 40) #Spread Verde

media = par_1['spread'].mean()
desviacion = par_1['spread'].std()
lim_sup = media + 2*desviacion
lim_inf = media - 2*desviacion
df_trades_abiertos = traer_trades_abiertos()

ultimo_spread = par_1['spread'].iloc[-1]

if ultimo_spread > lim_sup:
    enviar_trade_amercado(mt5.ORDER_TYPE_BUY,'WTI',0.1,'SPR')
elif ultimo_spread < lim_inf:
    enviar_trade_amercado(mt5.ORDER_TYPE_BUY,'BRENT',0.1,'SPR')
elif (ultimo_spread > 4) and (ultimo_spread > 5) and len(df_trades_abiertos) > 0:
    cerrar_trades(df_trades_abiertos)
else:
    print('No se cumplen las condiciones para abrir o cerrar trades')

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
    df_trades_abiertos = traer_trades_abiertos()

    ultimo_spread = par_1['spread'].iloc[-1]

    if ultimo_spread > lim_sup:
        enviar_trade_amercado(mt5.ORDER_TYPE_BUY,par2,0.1,'SPR')
    elif ultimo_spread < lim_inf:
        enviar_trade_amercado(mt5.ORDER_TYPE_BUY,par1,0.1,'SPR')
    elif (ultimo_spread > rango_inf_cierre ) and (ultimo_spread < rango_superio_cierre) and len(df_trades_abiertos) > 0:
        cerrar_trades(df_trades_abiertos)
    else:
        print('No se cumplen las condiciones para abrir o cerrar trades')
