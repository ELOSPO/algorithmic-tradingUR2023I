class PlantillaAuto():

    def __init__(self, fabricante, modelo, color):
        self.fabricante = fabricante
        self.modelo = modelo
        self.color = color
        self.encendido = False

    def encender_motor(self):
        if self.encendido == False:
            self.encendido = True
            print('El motor está encendido')
        else:
            print('El motor ya está encendido')
    def apagar_motor(self):
        if self.encendido == True:
            self.encendido = False
            print('El motor está apagado')
        else:
            print('El motor ya está apagado')        

suzuki = PlantillaAuto('Suzuki', 'Swift', 'Gris')

suzuki.encender_motor()
print(suzuki.encendido)

suzuki.apagar_motor()
print(suzuki.encendido)

print(suzuki.fabricante)