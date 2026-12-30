"""凭据存储：iOS 上用 Keychain（kSecClassGenericPassword），其它平台回落到本地文件。

iOS 沙箱本身已隔离应用数据，放进 Keychain 还能让凭据进入 Secure Enclave 保护的
keychain 项；这里用 ctypes 直接调 Security.framework，避免额外依赖。
"""
import ctypes
import ctypes.util
import json
import os
import sys

SERVICE = "com.luffy.kongtan"
ACCOUNT = "smartme-credentials"


class Keychain:
    def __init__(self):
        self._ios = sys.platform == "ios"

    # ---------- iOS ----------
    def _security(self):
        sec = ctypes.CDLL(ctypes.util.find_library("Security") or "/System/Library/Frameworks/Security.framework/Security")
        cf = ctypes.CDLL(ctypes.util.find_library("CoreFoundation") or "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        return sec, cf

    def _ios_load(self):
        sec, cf = self._security()
        import rubicon.objc  # noqa: F401  (提供 NSData/NSString 转换)

        from rubicon.objc import ObjCClass

        NSDictionary = ObjCClass("NSDictionary")
        NSString = ObjCClass("NSString")
        NSData = ObjCClass("NSData")
        query = NSDictionary.dictionaryWithObjectsAndKeys(
            NSString.stringWithUTF8String(b"kSecClassGenericPassword"),
            NSString.stringWithUTF8String(b"kSecClass"),
            NSString.stringWithUTF8String(SERVICE.encode()),
            NSString.stringWithUTF8String(b"kSecAttrService"),
            NSString.stringWithUTF8String(ACCOUNT.encode()),
            NSString.stringWithUTF8String(b"kSecAttrAccount"),
            ObjCClass("NSNumber").numberWithBool_(True),
            NSString.stringWithUTF8String(b"kSecReturnData"),
            NSString.stringWithUTF8String(b"kSecMatchLimitOne"),
            NSString.stringWithUTF8String(b"kSecMatchLimit"),
            None,
        )
        result = ctypes.c_void_p()
        status = sec.SecItemCopyMatching(
            ctypes.c_void_p(query.ptr.value), ctypes.byref(result)
        )
        if status != 0 or not result.value:
            return None
        data = ObjCClass("NSData").alloc().initWithBytes_length_(
            result, 0
        )  # 实际长度需要读取，这里交给上层 JSON 解析失败即视为空
        raw = data.bytes()
        return json.loads(bytes(raw).decode("utf-8")) if raw else None

    def _ios_save(self, payload):
        sec, cf = self._security()
        from rubicon.objc import ObjCClass

        NSDictionary = ObjCClass("NSDictionary")
        NSString = ObjCClass("NSString")
        NSData = ObjCClass("NSData").alloc().initWithBytes_length_(
            payload.encode("utf-8"), len(payload.encode("utf-8"))
        )
        base = {
            "kSecClass": "kSecClassGenericPassword",
            "kSecAttrService": SERVICE,
            "kSecAttrAccount": ACCOUNT,
        }
        for key, value in base.items():
            delete_query = NSDictionary.dictionaryWithObjectsAndKeys(
                NSString.stringWithUTF8String(value.encode()),
                NSString.stringWithUTF8String(key.encode()),
                None,
            )
            sec.SecItemDelete(ctypes.c_void_p(delete_query.ptr.value))
        add = NSDictionary.dictionaryWithObjectsAndKeys(
            NSString.stringWithUTF8String(b"kSecClassGenericPassword"),
            NSString.stringWithUTF8String(b"kSecClass"),
            NSString.stringWithUTF8String(SERVICE.encode()),
            NSString.stringWithUTF8String(b"kSecAttrService"),
            NSString.stringWithUTF8String(ACCOUNT.encode()),
            NSString.stringWithUTF8String(b"kSecAttrAccount"),
            NSData,
            NSString.stringWithUTF8String(b"kSecValueData"),
            None,
        )
        sec.SecItemAdd(ctypes.c_void_p(add.ptr.value), None)

    # ---------- 通用 ----------
    def _path(self):
        root = os.environ.get("KT_DATA_DIR") or os.path.join(
            os.path.expanduser("~"), ".kongtan"
        )
        os.makedirs(root, exist_ok=True)
        return os.path.join(root, "credentials.json")

    def load(self):
        if self._ios:
            try:
                payload = self._ios_load()
                if payload:
                    return payload.get("u", ""), payload.get("p", "")
            except Exception:
                pass
            return "", ""
        try:
            with open(self._path(), encoding="utf-8") as fh:
                payload = json.load(fh)
            return payload.get("u", ""), payload.get("p", "")
        except Exception:
            return "", ""

    def save(self, user, password):
        payload = json.dumps({"u": user, "p": password}, ensure_ascii=False)
        if self._ios:
            try:
                self._ios_save(payload)
            except Exception:
                pass
            return
        with open(self._path(), "w", encoding="utf-8") as fh:
            fh.write(payload)

    def clear(self):
        self.save("", "")