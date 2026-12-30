"""iOS 版入口：Toga 原生控件 + WKWebView 预览，复用与安卓完全相同的 Python 逻辑。

构建（需要 macOS + Xcode）：
    pip install briefcase
    briefcase create iOS
    briefcase build iOS
    briefcase package iOS --adhoc-sign        # 或用你的开发者证书正式签名
"""
import datetime

import toga
from toga.style import Pack
from toga.style.pack import COLUMN, ROW

from .keychain import Keychain
from .runner import KongtanRunner

AREAS = [("SZX", "深圳"), ("NKG", "南京"), ("CAN", "广州"), ("XIY", "西安"), ("HRB", "哈尔滨")]


class KongtanApp(toga.App):
    def startup(self):
        self.runner = None
        self.keychain = Keychain()

        self.start_date = toga.TextInput(value=self._today(), style=Pack(flex=1, font_size=12))
        self.end_date = toga.TextInput(value=self._today(), style=Pack(flex=1, font_size=12))
        self.area_select = toga.Selection(
            items=[f"{name}（{code}）" for code, name in AREAS] + ["全部"],
            style=Pack(flex=1, font_size=12),
        )
        self.account_label = toga.Label("", style=Pack(font_size=11))
        self.status = toga.Label("环境就绪", style=Pack(font_size=11, padding=(4, 0)))
        self.webview = toga.WebView(style=Pack(flex=1))

        date_row = toga.Box(
            children=[
                toga.Label("日期", style=Pack(font_size=12, padding=(6, 6, 0, 0))),
                self.start_date,
                toga.Label("至", style=Pack(font_size=12, padding=(6, 6, 0, 6))),
                self.end_date,
            ],
            style=Pack(direction=ROW, padding=(8, 8, 0, 8)),
        )
        area_row = toga.Box(
            children=[
                toga.Label("区域", style=Pack(font_size=12, padding=(6, 6, 0, 0))),
                self.area_select,
            ],
            style=Pack(direction=ROW, padding=(4, 8, 0, 8)),
        )
        button_row = toga.Box(
            children=[
                toga.Button("生成报告", on_press=self.generate, style=Pack(flex=1)),
                toga.Button("账号", on_press=self.change_account, style=Pack(flex=1)),
            ],
            style=Pack(direction=ROW, padding=(8, 8, 0, 8)),
        )

        self.main_window = toga.MainWindow(title=self.formal_name)
        self.main_window.content = toga.Box(
            children=[date_row, area_row, button_row, self.account_label, self.status, self.webview],
            style=Pack(direction=COLUMN, flex=1),
        )
        self.main_window.show()
        self._refresh_account()
        self.status.text = "就绪：选择日期和区域后点“生成报告”"

    @staticmethod
    def _today():
        return datetime.date.today().strftime("%Y-%m-%d")

    def _selected_area(self):
        text = self.area_select.value
        for code, name in AREAS:
            if text.startswith(name):
                return code
        return ""

    def _refresh_account(self):
        user, _ = self.keychain.load()
        self.account_label.text = f"账号：{user or '默认（A25416）'}"

    def change_account(self, widget):
        user_box = toga.TextInput(placeholder="工号 / 用户名")
        pass_box = toga.TextInput(placeholder="密码", password=True)

        def on_save(w):
            self.keychain.save(user_box.value.strip(), pass_box.value)
            self._refresh_account()
            dialog.close()

        def on_reset(w):
            self.keychain.clear()
            self._refresh_account()
            dialog.close()

        dialog = toga.Window(title="SMART ME 账号")
        dialog.content = toga.Box(
            children=[
                user_box,
                pass_box,
                toga.Box(
                    children=[
                        toga.Button("保存", on_press=on_save, style=Pack(flex=1)),
                        toga.Button("恢复默认", on_press=on_reset, style=Pack(flex=1)),
                    ],
                    style=Pack(direction=ROW, padding=(6, 0, 0, 0)),
                ),
            ],
            style=Pack(direction=COLUMN, padding=12),
        )
        dialog.show()

    async def generate(self, widget):
        self.status.text = "正在登录 SMART ME 并抓取任务…"
        user, password = self.keychain.load()
        if self.runner is None:
            self.runner = KongtanRunner()
        try:
            html = self.runner.run(
                start=self.start_date.value.strip(),
                end=self.end_date.value.strip(),
                areas_csv=self._selected_area(),
                username=user or "",
                password=password or "",
                log=self._log,
            )
        except BaseException as exc:  # noqa: BLE001
            self.status.text = f"失败：{exc}"
            return
        self.status.text = f"已生成 {len(html)} 字符（未写入文件）"
        self.webview.set_content("about:blank", html)

    def _log(self, line):
        self.status.text = line[:120]


def main():
    return KongtanApp("孔探任务生成器", "com.luffy.kongtan")
