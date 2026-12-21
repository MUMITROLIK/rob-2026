"""Місія № 2: знайти червоний маяк і зупинитись біля нього.

Ускладнення № 4: стартова позиція невідома, GPS у керуванні не
використовується. Версія 4 (06.12.2026); попередня - misiya_v3_21-10.py.
"""
from ev3dev2.motor import MoveTank, OUTPUT_A, OUTPUT_B, SpeedPercent
from ev3dev2.sensor import INPUT_2, INPUT_3, INPUT_6, INPUT_7
from ev3dev2.sensor.lego import UltrasonicSensor, GyroSensor
from ev3dev2.sensor.virtual import CameraSensor
import time

# Пороги й коефіцієнти: змінюються між серіями прогонів.
TAIMAUT = 30       # с: найдовше в одному стані
LIMIT = 60         # с: найдовше весь прогін (критерій успіху)
STOP = 12          # см: поріг зупинки (запас до межі 15 см)
BLYZKO_PX = 250    # пікселів червоного, коли маяк уже поруч
MALO_PX = 150      # менше пікселів і вже близько: це не маяк
RED_A = [0, 12, 60, 100, 35, 100]      # відтінок червоного: 0-12 ...
RED_B = [348, 360, 60, 100, 35, 100]   # ... і 348-360
PEREPYNKA = 25     # кадрів без червоного, що терпимо при наведенні
VTRATA = 150       # кадрів без червоного по дорозі до маяка (≈ 15 с)
MINPX = 1          # найменша пляма-маяк (далекий маяк: 1-2 пікселі)
PERESHKODA = 22    # см: ближче цього не червоне = перешкода
OBLYK = 45         # см: ближче - не їдемо далі при переїзді
KRUK = 28          # швидкість обертання, %
OBKHID_KUT = 55    # градусів повороту при обході перешкоди
OBKHID_T = 2.2     # с: проїхати вбік після повороту
OBKHID_MAX = 3     # скільки обходів дозволено за прогін
V_DALEKO = 55      # швидкість підʼїзду, % (відстань > 80 см)
V_SEREDNIO = 35    # % (40-80 см)
V_BLYZKO = 12      # % (ближче 40 см)

tank = MoveTank(OUTPUT_A, OUTPUT_B)
ultra = UltrasonicSensor(INPUT_2)
gyro = GyroSensor(INPUT_3)
cam = CameraSensor(INPUT_6)    # камера: порт 6 (додана в конфігурації)
diag = UltrasonicSensor(INPUT_7)  # вправо вперед під 45 градусів
time.sleep(0.5)

stan = "poshuk"
pochatok = time.time()    # початок прогону
vkhid = pochatok          # коли увійшли в поточний стан
poterya = 0               # скільки кадрів поспіль червоного не видно
ostannii = 0              # куди була зміщена пляма: -1 ліворуч, 1 праворуч
skan = []                 # (кут, відстань) за оберт: де найбільше місця
cil = 360                 # кут, до якого довертаємо під час переїзду
kurs = 0                  # курс на маяк: тримаємо його, коли маяк мигає
kurs0 = 0                 # курс на початку обходу перешкоди
storona = 1               # куди обходимо: 1 праворуч, -1 ліворуч
obkhody = 0               # скільки обходів уже зроблено


def chervonyi():
    """Найбільша червона пляма на знімку: [пікселів, cx, cy, ...]."""
    cam.capture_image()
    plyamy = cam.find_blobs(RED_A, MINPX) + cam.find_blobs(RED_B, MINPX)
    naikrashcha = None
    for p in plyamy:
        if naikrashcha is None or p[0] > naikrashcha[0]:
            naikrashcha = p
    return naikrashcha


def shvydkist(vidstan):
    """Швидкість підʼїзду: чим ближче до перешкоди, тим повільніше."""
    if vidstan > 80:
        return V_DALEKO
    if vidstan > 40:
        return V_SEREDNIO
    return V_BLYZKO


def perekhid(novyi):
    """Єдине місце, де змінюється стан: друк і дії при вході."""
    global stan, vkhid, poterya, skan, kurs, kurs0, storona
    print("%s -> %s" % (stan, novyi))
    stan = novyi
    vkhid = time.time()
    poterya = 0
    if novyi == "pidhid":
        kurs = gyro.angle           # курс на маяк, який тримаємо
    if novyi == "obkhid":
        kurs0 = gyro.angle
        storona = ostannii if ostannii != 0 else 1
        sp = diag.distance_centimeters
        if storona > 0 and sp < 30:
            storona = -1
            print("датчик INPUT_7: праворуч %.1f см, обхід ліворуч" % sp)
    if novyi == "poshuk":
        gyro.reset()                # кут повороту рахуємо від оберту
        skan = []


while stan != "gotovo":
    d = ultra.distance_centimeters
    b = chervonyi()
    if b is None:
        poterya += 1
    else:
        poterya = 0
        ostannii = 1 if b[1] > 50 else -1
        if stan == "pidhid" and abs(b[1] - 50) <= 10:
            kurs = gyro.angle       # маяк по центру: запамʼятовуємо курс

    if stan == "poshuk":            # крутимось на місці й шукаємо червоне
        tank.on(SpeedPercent(KRUK), SpeedPercent(-KRUK))
        skan.append((abs(gyro.angle), d))
        if b:
            tank.off()
            perekhid("navedennya")
        elif abs(gyro.angle) >= 360:    # повний оберт - червоного нема
            tank.off()
            naikr = max(skan, key=lambda s: s[1])
            cil = 360 + naikr[0]    # довертаємо до найбільшого простору
            perekhid("pereizd")

    elif stan == "navedennya":      # червону пляму - в середину кадру
        if b is None:
            tank.on(SpeedPercent(6 * ostannii),
                    SpeedPercent(-6 * ostannii))
            if poterya > PEREPYNKA:
                tank.off()
                perekhid("poshuk")
        elif abs(b[1] - 50) <= 6:
            tank.off()
            perekhid("pidhid")
        elif b[1] > 50:
            tank.on(SpeedPercent(8), SpeedPercent(-8))
        else:
            tank.on(SpeedPercent(-8), SpeedPercent(8))

    elif stan == "pidhid":          # їдемо до червоного, правимо курс
        if b is None:               # маяк мигає: їдемо за гіроскопом
            v = shvydkist(d)
            pomylka = max(-20, min(20, gyro.angle - kurs))
            tank.on(SpeedPercent(v - 0.8 * pomylka),
                    SpeedPercent(v + 0.8 * pomylka))
            if d < PERESHKODA:
                tank.off()
                perekhid("pereizd")
            elif poterya > VTRATA:
                tank.off()
                perekhid("poshuk")
        elif d < STOP and b[0] >= BLYZKO_PX:    # поруч, це червоне
            tank.off()
            time.sleep(0.3)
            print("зупинка: показ %.1f см, фактично %.1f см"
                  % (d, ultra.distance_centimeters))
            perekhid("gotovo")
        elif d < PERESHKODA and b[0] < MALO_PX:     # заважає не червоне
            tank.off()
            if obkhody < OBKHID_MAX:
                obkhody += 1
                perekhid("obkhid")
            else:
                perekhid("pereizd")
        else:
            e = b[1] - 50
            v = shvydkist(d)
            tank.on(SpeedPercent(v + 0.2 * e), SpeedPercent(v - 0.2 * e))

    elif stan == "obkhid":          # повернути від перешкоди до плями
        if abs(gyro.angle - kurs0) < OBKHID_KUT:
            tank.on(SpeedPercent(KRUK * storona),
                    SpeedPercent(-KRUK * storona))
        else:
            tank.off()
            perekhid("obkhid2")

    elif stan == "obkhid2":         # проїхати вбік повз перешкоду
        if d < PERESHKODA:
            tank.off()
            perekhid("pereizd")
        elif time.time() - vkhid < OBKHID_T:
            tank.on(SpeedPercent(30), SpeedPercent(30))
        else:
            tank.off()
            perekhid("navedennya")

    elif stan == "pereizd":         # довернути, проїхати, дивитись знову
        if b and d > OBLYK and abs(gyro.angle) >= cil \
                and time.time() - vkhid > 5:
            tank.off()              # відʼїхали достатньо й бачимо червоне
            perekhid("navedennya")
        elif abs(gyro.angle) < cil:
            tank.on(SpeedPercent(KRUK), SpeedPercent(-KRUK))
        elif d > OBLYK and time.time() - vkhid < 12:
            tank.on(SpeedPercent(25), SpeedPercent(25))
        else:
            tank.off()
            perekhid("poshuk")

    if stan != "gotovo" and time.time() - vkhid > TAIMAUT:
        print("таймаут у стані", stan)
        tank.off()
        break
    if time.time() - pochatok > LIMIT:
        print("перевищено ліміт прогону", LIMIT, "с")
        tank.off()
        break
