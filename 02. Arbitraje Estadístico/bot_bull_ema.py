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


rates = mt5.copy_rates_from_pos('EURUSD',mt5.TIMEFRAME_M1,0,9999) # Traemos la tupla de datos de los últimos 9999 minutos del activo XAUUSD
tabla = pd.DataFrame(rates)
tabla['time'] = pd.to_datetime(tabla['time'], unit = 's')
tabla['ema_corta'] = ta.ema(tabla['close'], 20)
tabla['ema_larga'] = ta.ema(tabla['close'], 100)
tabla['rsi'] = ta.rsi(tabla['close'], 14)

ema_corta_actual = tabla['ema_corta'].iloc[-1]
ema_corta_anterior = tabla['ema_corta'].iloc[-2]
ema_larga_actual = tabla['ema_larga'].iloc[-1]
ema_larga_anterior = tabla['ema_larga'].iloc[-2]
rsi_actual = tabla['rsi'].iloc[-1]
min_10_periodos = tabla['close'].iloc[-10:].min()
ultimo_cierre = tabla['close'].iloc[-1]
 
if rsi_actual > 50:
    if (ema_corta_actual > ema_larga_actual) and (ema_corta_anterior < ema_larga_anterior):
        enviar_trade_amercado(mt5.ORDER_TYPE_BUY, 'EURUSD', 0.01, 'CEMA', ultimo_cierre + 3*(abs(ultimo_cierre - min_10_periodos)), min_10_periodos )
    else:
        print('No se cumplen las condiciones para abrir una operación de compra')
else:
    print('El RSI es menor a 50, no se cumplen las condiciones para abrir una operación de compra')

def bot_bull_ema(activo,timeframe,periodo_ema_corta,periodo_ema_larga,periodo_rsi,volumen,valor_critico_rsi,multiplicador_tp):
    rates = mt5.copy_rates_from_pos(activo,timeframe,0,9999) # Traemos la tupla de datos de los últimos 9999 minutos del activo XAUUSD
    tabla = pd.DataFrame(rates)
    tabla['time'] = pd.to_datetime(tabla['time'], unit = 's')
    tabla['ema_corta'] = ta.ema(tabla['close'], periodo_ema_corta)
    tabla['ema_larga'] = ta.ema(tabla['close'], periodo_ema_larga)
    tabla['rsi'] = ta.rsi(tabla['close'], periodo_rsi)

    ema_corta_actual = tabla['ema_corta'].iloc[-1]
    ema_corta_anterior = tabla['ema_corta'].iloc[-2]
    ema_larga_actual = tabla['ema_larga'].iloc[-1]
    ema_larga_anterior = tabla['ema_larga'].iloc[-2]
    rsi_actual = tabla['rsi'].iloc[-1]
    min_10_periodos = tabla['close'].iloc[-10:].min()
    ultimo_cierre = tabla['close'].iloc[-1]
    
    if rsi_actual > valor_critico_rsi:
        if (ema_corta_actual > ema_larga_actual) and (ema_corta_anterior < ema_larga_anterior):
            enviar_trade_amercado(mt5.ORDER_TYPE_BUY, activo, volumen, 'CEMA', ultimo_cierre + multiplicador_tp*(abs(ultimo_cierre - min_10_periodos)), min_10_periodos )
        else:
            print('No se cumplen las condiciones para abrir una operación de compra')
    else:
        print(f'El RSI es menor a {valor_critico_rsi}, no se cumplen las condiciones para abrir una operación de compra')

    #cierre emergencia
    ops_abiertas_df = traer_trades_abiertos()
    if len(ops_abiertas_df) > 0:
        profit_total = ops_abiertas_df['profit'].sum()
        if profit_total < -50:
            cerrar_trades(ops_abiertas_df)
            print('Se cerraron todas las operaciones abiertas por pérdida mayor a 50 USD')



import time
lista_activos = ['EURUSD','GBPUSD','AUDNZD']

while True:
    for activo in lista_activos:
        bot_bull_ema(activo,mt5.TIMEFRAME_M1,20,100,14,0.01,50,3)
    time.sleep(60)
