"""复用安卓版同一份逻辑：marshal 加载原 exe 里的 code object，直接驱动 BSIWork。"""
import datetime
import marshal
import os
import re
import sys
import time
import types

MOBILE_CSS = open(
    os.path.join(os.path.dirname(__file__), "resources", "mobile.css"), encoding="utf-8"
).read()
MOBILE_JS = open(
    os.path.join(os.path.dirname(__file__), "resources", "mobile.js"), encoding="utf-8"
).read()

SUMMARY_TABLE_RE = r"<table[^>]*night_work_info[\s\S]*?</table>"
SUMMARY_TITLE_RE = r"<h[1-3][^>]*>[^<]*评估表[^<]*</h[1-3]>"


class KongtanRunner:
    def __init__(self):
        self.base = os.path.join(os.path.dirname(__file__), "resources")
        self._globs = None

    # ---------- 运行环境 ----------
    def _module(self):
        if self._globs is not None:
            return self._globs
        sys._MEIPASS = self.base
        if "webbrowser" not in sys.modules:
            stub = types.ModuleType("webbrowser")
            stub.open = lambda *a, **k: False
            stub.open_new_tab = lambda *a, **k: False
            sys.modules["webbrowser"] = stub
        with open(os.path.join(self.base, "safe_get_work_list_R8.pyc"), "rb") as fh:
            blob = fh.read()
        try:
            code = marshal.loads(blob)
        except ValueError as exc:
            raise RuntimeError(
                "包内 pyc 与本机 Python 版本不匹配（需要 CPython 3.12，"
                f"当前 {sys.version.split()[0]}）：{exc}"
            ) from exc
        globs = {"__name__": "kongtan_generator"}
        exec(code, globs)  # noqa: S102 - 这是被逆向出来的原版逻辑
        self._globs = globs
        return globs

    @staticmethod
    def _install_retry():
        import requests
        from requests import exceptions as rexc

        if getattr(requests.Session.request, "_kt_retry", False):
            return
        original = requests.Session.request

        def request(self, method, url, **kwargs):
            kwargs.setdefault("timeout", 40)
            last_exc = None
            last_resp = None
            for attempt in range(3):
                try:
                    resp = original(self, method, url, **kwargs)
                except rexc.RequestException as exc:
                    last_exc = exc
                    time.sleep(1.5 * (attempt + 1))
                    continue
                if resp.status_code >= 500:
                    last_resp = resp
                    time.sleep(1.5 * (attempt + 1))
                    continue
                return resp
            if last_resp is not None:
                return last_resp
            raise last_exc

        request._kt_retry = True
        requests.Session.request = request

    @staticmethod
    def _dates(start, end):
        if not start and not end:
            return None
        fmt = "%Y-%m-%d"
        d0 = datetime.datetime.strptime(start or end, fmt).date()
        d1 = datetime.datetime.strptime(end or start, fmt).date()
        if d1 < d0:
            d0, d1 = d1, d0
        out, cur = [], d0
        while cur <= d1 and len(out) < 31:
            out.append(cur.strftime(fmt))
            cur += datetime.timedelta(days=1)
        return out

    # ---------- 主流程 ----------
    def run(self, start="", end="", areas_csv="", username="", password="", log=None):
        self._install_retry()
        globs = self._module()
        from jinja2 import Environment, FileSystemLoader

        if username and password:
            globs["LOGIN_DATA"] = {"username": username, "password": password}

        days = self._dates(start.strip(), end.strip())
        areas = [a for a in (areas_csv or "").split(",") if a] or None

        if log:
            log("正在登录 SMART ME…")
        try:
            work = globs["BSIWork"](days, areas)
        except BaseException as exc:  # 登录失败会走 input()，iOS 上必然抛异常
            raise RuntimeError("登录失败：用户名或密码不正确（请在“账号”里重新填写）") from exc

        multi_day_data, areas_map = work.get_all_day_list()
        day_task_dict = {}
        for key, per_area in multi_day_data.items():
            try:
                day_task_dict[key] = sum(len(v.values()) for v in per_area.values())
            except Exception:
                day_task_dict[key] = 0

        env = Environment(
            loader=FileSystemLoader(os.path.join(self.base, "templates")),
            autoescape=True,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        html = env.get_template("深航孔探任务模板-全国 R6.html").render(
            multi_day_data=multi_day_data,
            day_task_dict=day_task_dict,
            areas_map=areas_map,
        )
        if log:
            log("已生成，准备渲染…")
        return self._mobile(html)

    @staticmethod
    def _mobile(html):
        html = re.sub(SUMMARY_TABLE_RE, "", html)
        html = re.sub(SUMMARY_TITLE_RE, "", html)
        head = (
            '<meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=3, user-scalable=yes">'
            f"<style>{MOBILE_CSS}</style>"
        )
        html = html.replace("<head>", "<head>" + head, 1) if "<head>" in html else head + html
        html = html.replace("</body>", f"<script>{MOBILE_JS}</script></body>", 1) if "</body>" in html else html + f"<script>{MOBILE_JS}</script>"
        return html
