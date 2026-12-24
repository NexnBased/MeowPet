import math
import random
import sys
import time
from pathlib import Path

from PyQt5.QtCore import QPointF, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QImage, QPainter, QPixmap
from PyQt5.QtWidgets import QApplication, QMenu, QWidget
from pynput import mouse, keyboard

CELL = 32
SIZE = 64
WINDOW = SIZE + 40
ROW_LOOK = 1
ROW_SLEEP = 3
ROW_RUN = 9
ROW_RUN2 = 13
D_DOWN, D_LEFT, D_RIGHT = 0, 8, 16
SLEEP_TIMEOUT = 22.0
IDLE, FOLLOW, WALK, SLEEP, DRAG, JUMP = range(6)


def find_file(name):
    here = Path(__file__).resolve().parent
    roots = [
        here,
        here.parent,
        here.parent.parent,
        here.parent.parent.parent,
        Path.cwd(),
    ]
    folders = ("assets/Cats", "assets/cats", "assets/Cat", "assets/cat", "assets") ## DONT CHANGE

    for root in roots:
        for folder in folders:
            file_path = root / folder / name
            if file_path.is_file():
                return file_path
    return None


def load_pixmap(path):
    if path is None:
        return None
    image = QImage(str(path))
    if image.isNull():
        return None
    return QPixmap.fromImage(image)


class Sheet:
    def __init__(self, pix):
        self.pix = pix
        self.cache = {}

    def frame(self, row, col):
        key = (row, col)
        if key not in self.cache:
            cell = self.pix.copy(col * CELL, row * CELL, CELL, CELL)
            self.cache[key] = cell.scaled(
                SIZE, SIZE, Qt.KeepAspectRatio, Qt.FastTransformation
            )
        return self.cache[key]


class CatPet(QWidget):
    def __init__(self, cat_pix, ghost_pix):
        super().__init__()
        self.cat_sheet = Sheet(cat_pix)
        self.ghost_sheet = None
        if ghost_pix is not None and ghost_pix.size() == cat_pix.size():
            self.ghost_sheet = Sheet(ghost_pix)
        self.sheet = self.cat_sheet

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.resize(WINDOW, WINDOW)

        scr = QApplication.primaryScreen().availableGeometry()
        self.bottom_y = scr.bottom() - self.height() + 10
        self.move(scr.center().x() - self.width() // 2, self.bottom_y)

        now = time.time()
        self.now = now
        self.last_tick = now
        self.anim_t = 0.0
        self.t = 0
        self.last_activity = now

        self.state = IDLE
        self.dir = 1

        self.idle_phase = 0
        self.phase_start = now
        self.look_dir = D_DOWN
        self.look_time = now

        self.walk_start = now
        self.walk_dur = 10.0
        self.walk_mode = "run"
        self.walk_mode_time = now

        self.follow_until = 0.0
        self.follow_target = 0
        self.cursor_x = 0
        self.mouse_moved = False
        self.key_pressed = False

        self.jump_start = now
        self.jump_dur = 0.85
        self.jump_dir = 1
        self.jump_offset = 0.0
        self.last_jump = now - 10

        self.drag_off = None

        self.mouse_listener = mouse.Listener(on_move=self.on_mouse)
        self.keyboard_listener = keyboard.Listener(on_press=self.on_key)
        self.mouse_listener.start()
        self.keyboard_listener.start()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(33)

    def on_mouse(self, x, _):
        self.cursor_x = x
        self.mouse_moved = True

    def on_key(self, _):
        self.key_pressed = True

    def enter_idle(self, now):
        self.state = IDLE
        self.idle_phase = 0
        self.phase_start = now
        self.look_dir = D_DOWN
        self.look_time = now

    def wake(self):
        if self.state == SLEEP:
            self.sheet = self.cat_sheet
            self.enter_idle(time.time())

    def start_walk(self):
        self.state = WALK
        self.dir = random.choice((-1, 1))
        self.walk_start = time.time()
        self.walk_dur = random.uniform(7.0, 12.0)
        self.walk_mode = "run"
        self.walk_mode_time = time.time()

    def start_jump(self, now):
        self.state = JUMP
        self.jump_start = now
        self.jump_dir = random.choice((-1, 1))
        self.last_jump = now
        self.jump_offset = 0.0

    def tick(self):
        now = time.time()
        dt = now - self.last_tick
        if dt > 0.1:
            dt = 0.1
        self.last_tick = now
        self.now = now
        self.anim_t += dt
        self.t += 1

        scr = QApplication.primaryScreen().availableGeometry()
        min_x = scr.left() + 5
        max_x = scr.right() - self.width() - 5

        if self.mouse_moved:
            self.mouse_moved = False
            self.last_activity = now
            self.wake()
            if self.state not in (DRAG, JUMP):
                self.follow_until = now + 2.5
                tx = max(min_x, min(max_x, self.cursor_x - self.width() // 2))
                self.follow_target = tx
                self.state = FOLLOW

        if self.key_pressed:
            self.key_pressed = False
            self.last_activity = now
            self.wake()
            if self.state != DRAG and now - self.last_jump > 0.35:
                self.start_jump(now)

        if self.state == FOLLOW:
            dx = self.follow_target - self.x()
            if now > self.follow_until or abs(dx) <= 4:
                self.enter_idle(now)
            else:
                self.dir = 1 if dx > 0 else -1
                nx = max(min_x, min(max_x, self.x() + self.dir * 3))
                if nx == self.x():
                    self.enter_idle(now)
                else:
                    self.move(nx, self.y())

        elif self.state == IDLE:
            if now - self.last_activity > SLEEP_TIMEOUT:
                self.state = SLEEP
                self.sheet = self.ghost_sheet or self.cat_sheet
                self.idle_phase = 0
            elif self.idle_phase == 0:
                if now - self.look_time > 1.2:
                    self.look_dir = random.choice((D_DOWN, D_LEFT, D_RIGHT))
                    self.look_time = now
                if now - self.phase_start > 4.0:
                    self.idle_phase = 1
                    self.phase_start = now
            elif self.idle_phase == 1:
                if now - self.phase_start > 2.5:
                    self.idle_phase = 2
                    self.phase_start = now
                    self.look_dir = D_DOWN
                    self.look_time = now
            elif self.idle_phase == 2:
                if now - self.look_time > 1.2:
                    self.look_dir = random.choice((D_DOWN, D_LEFT, D_RIGHT))
                    self.look_time = now
                if now - self.phase_start > 3.0:
                    self.start_walk()

        elif self.state == WALK:
            if now - self.walk_start > self.walk_dur:
                self.enter_idle(now)
            else:
                md = 2.5 if self.walk_mode in ("run", "run2") else 1.5
                if now - self.walk_mode_time > md:
                    if self.walk_mode == "run":
                        self.walk_mode = "run2"
                    elif self.walk_mode == "run2":
                        self.walk_mode = "pause"
                    else:
                        self.walk_mode = "run"
                    self.walk_mode_time = now
                if self.walk_mode != "pause":
                    speed = 2 if self.walk_mode == "run" else 3
                    nx = self.x() + self.dir * speed
                    if nx <= min_x:
                        nx = min_x
                        self.dir = 1
                    elif nx >= max_x:
                        nx = max_x
                        self.dir = -1
                    self.move(nx, self.y())

        elif self.state == JUMP:
            elapsed = now - self.jump_start
            if elapsed > self.jump_dur:
                self.jump_offset = 0.0
                self.enter_idle(now)
            else:
                self.jump_offset = abs(
                    math.sin(elapsed / self.jump_dur * math.pi * 3)
                ) * 35
                nx = self.x() + self.jump_dir * 4
                if nx <= min_x:
                    nx = min_x
                    self.jump_dir = 1
                elif nx >= max_x:
                    nx = max_x
                    self.jump_dir = -1
                self.move(nx, self.y())

        self.update()

    def current_anim(self):
        if self.state == SLEEP:
            return ROW_SLEEP, D_DOWN, 2
        if self.state == DRAG:
            return ROW_RUN, D_DOWN, 0
        if self.state == JUMP:
            elapsed = self.now - self.jump_start
            row = ROW_RUN2 if elapsed > self.jump_dur / 2 else ROW_RUN
            d = D_LEFT if self.jump_dir < 0 else D_RIGHT
            return row, d, 9
        if self.state == WALK:
            d = D_LEFT if self.dir < 0 else D_RIGHT
            if self.walk_mode == "run":
                return ROW_RUN, d, 7
            if self.walk_mode == "run2":
                return ROW_RUN2, d, 7
            return ROW_LOOK, D_DOWN, 0
        if self.state == FOLLOW:
            d = D_LEFT if self.dir < 0 else D_RIGHT
            if abs(self.follow_target - self.x()) > 80:
                return ROW_RUN2, d, 9
            return ROW_RUN, d, 8
        if self.idle_phase == 1:
            return ROW_LOOK, D_DOWN, 0
        return ROW_LOOK, self.look_dir, 5

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)

        row, d, fps = self.current_anim()
        frame = 0
        if fps > 0:
            frame = int(self.anim_t * fps) % 8
        pix = self.sheet.frame(row, d + frame)

        x = (self.width() - SIZE) // 2
        y = (self.height() - SIZE) // 2 + 4 - int(self.jump_offset)
        p.drawPixmap(x, y, pix)

        if self.state == SLEEP:
            for i in range(3):
                phase = (self.t * 0.012 + i * 0.33) % 1.0
                alpha = int(220 * (1 - phase))
                p.setPen(QColor(61, 43, 31, alpha))

                font = QFont()
                font.setPointSize(int(9 + phase * 9))
                font.setBold(True)
                p.setFont(font)
                p.drawText(QPointF(72 + phase * 14, 30 - phase * 32), "Z")

        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag_off = e.globalPos() - self.pos()
            self.state = DRAG
            self.last_activity = time.time()
            e.accept()

    def mouseMoveEvent(self, e):
        if self.drag_off is not None and (e.buttons() & Qt.LeftButton):
            self.move(e.globalPos() - self.drag_off)
            self.last_activity = time.time()
            e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag_off = None
            self.move(self.x(), self.bottom_y)
            self.enter_idle(time.time())
            self.last_activity = time.time()
            e.accept()

    def contextMenuEvent(self, e):
        menu = QMenu(self)
        a1 = menu.addAction("Wake up")
        menu.addSeparator()
        a2 = menu.addAction("Quit")
        r = menu.exec_(e.globalPos())
        if r == a2:
            self.stop_listeners()
            QApplication.quit()
        elif r == a1:
            self.wake()

    def stop_listeners(self):
        self.mouse_listener.stop()
        self.keyboard_listener.stop()

    def closeEvent(self, e):
        self.stop_listeners()
        super().closeEvent(e)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    cat_pix = load_pixmap(find_file("gold_0.png")) #CHANGE THIS FILENAME TO CHANGE THE CAT COLOUR!!!!
    if cat_pix is None:
        sys.exit(1)
    ghost_pix = load_pixmap(find_file("ghost_0.png")) ## GHOST CAT ## CHANGE IF U WANNA
    cat = CatPet(cat_pix, ghost_pix)
    cat.show()
    sys.exit(app.exec_())
