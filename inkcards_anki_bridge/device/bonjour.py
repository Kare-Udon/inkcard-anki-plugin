"""通过 macOS 的 mDNSResponder 注册地址，避免与系统争用 UDP 5353。"""
import ctypes as C
import select
import socket

Ptr = C.c_void_p
U16 = C.c_uint16
U32 = C.c_uint32
Reply = C.CFUNCTYPE(None, Ptr, Ptr, U32, C.c_int32, Ptr)


def check(code):
    if code:
        raise OSError(code, "Bonjour registration failed")


class Bonjour:
    def __init__(self, name, interfaces):
        lib = self.lib = C.CDLL("/usr/lib/libSystem.B.dylib")
        lib.DNSServiceCreateConnection.argtypes = [C.POINTER(Ptr)]
        lib.DNSServiceRegisterRecord.argtypes = [
            Ptr, C.POINTER(Ptr), U32, U32, C.c_char_p, U16, U16, U16, Ptr, U32, Reply, Ptr,
        ]
        for func in (lib.DNSServiceRefSockFD, lib.DNSServiceProcessResult, lib.DNSServiceRefDeallocate):
            func.argtypes = [Ptr]
        lib.DNSServiceRefDeallocate.restype = None
        self.ref = Ptr()
        self.error = 0
        self.pending = len(interfaces)
        self.callback = Reply(self._registered)
        check(lib.DNSServiceCreateConnection(C.byref(self.ref)))
        try:
            self.fd = lib.DNSServiceRefSockFD(self.ref)
            for ip, index in interfaces:
                # dns_sd.h: Unique，类型 A，类 IN，生存期 15 秒。
                check(lib.DNSServiceRegisterRecord(
                    self.ref, C.byref(Ptr()), 0x20, index, (name + ".").encode(),
                    1, 1, 4, socket.inet_aton(ip), 15, self.callback, None,
                ))
        except Exception:
            self.close()
            raise

    def _registered(self, ref, record, flags, error, context):
        self.error = self.error or error
        self.pending -= 1

    def ready(self):
        while select.select([self.fd], [], [], 0)[0]:
            check(self.lib.DNSServiceProcessResult(self.ref))
            check(self.error)
        return self.pending <= 0

    def close(self):
        if self.ref:
            self.lib.DNSServiceRefDeallocate(self.ref)
            self.ref = None
            self.callback = None
