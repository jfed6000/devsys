/* silent.py check 24 (D125): long constants in every use, compiled by
 * Linux wcc68 and by native wcc68 in the 6809 model; the raw output must
 * be the same. A long constant made an int (65536L, 0x10000) was 0 on the
 * 6809 ("clra / clrb") but 65536 on Linux ("ldd #0"), and wco68 then
 * shared the 6809's function endings, not Linux's. */
long la; int ia;
long f0() { return 0; }
int f1() { return 0; }
void f2() { la = 0; }
int f3(x) long x; { return x == 0; }
long f4(x) long x; { return x * 0; }
void f5() { ia = 0; }
unsigned long f6() { return 0; }
int f7() { return la < 0; }
long f8() { return 0L; }
int f9() { return 0L; }
void f10() { la = 0L; }
int f11(x) long x; { return x == 0L; }
long f12(x) long x; { return x * 0L; }
void f13() { ia = 0L; }
unsigned long f14() { return 0L; }
int f15() { return la < 0L; }
long f16() { return 1L; }
int f17() { return 1L; }
void f18() { la = 1L; }
int f19(x) long x; { return x == 1L; }
long f20(x) long x; { return x * 1L; }
void f21() { ia = 1L; }
unsigned long f22() { return 1L; }
int f23() { return la < 1L; }
long f24() { return 65535L; }
int f25() { return 65535L; }
void f26() { la = 65535L; }
int f27(x) long x; { return x == 65535L; }
long f28(x) long x; { return x * 65535L; }
void f29() { ia = 65535L; }
unsigned long f30() { return 65535L; }
int f31() { return la < 65535L; }
long f32() { return 65536L; }
int f33() { return 65536L; }
void f34() { la = 65536L; }
int f35(x) long x; { return x == 65536L; }
long f36(x) long x; { return x * 65536L; }
void f37() { ia = 65536L; }
unsigned long f38() { return 65536L; }
int f39() { return la < 65536L; }
long f40() { return -1L; }
int f41() { return -1L; }
void f42() { la = -1L; }
int f43(x) long x; { return x == -1L; }
long f44(x) long x; { return x * -1L; }
void f45() { ia = -1L; }
unsigned long f46() { return -1L; }
int f47() { return la < -1L; }
long f48() { return 70000L; }
int f49() { return 70000L; }
void f50() { la = 70000L; }
int f51(x) long x; { return x == 70000L; }
long f52(x) long x; { return x * 70000L; }
void f53() { ia = 70000L; }
unsigned long f54() { return 70000L; }
int f55() { return la < 70000L; }
long f56() { return 0x10000; }
int f57() { return 0x10000; }
void f58() { la = 0x10000; }
int f59(x) long x; { return x == 0x10000; }
long f60(x) long x; { return x * 0x10000; }
void f61() { ia = 0x10000; }
unsigned long f62() { return 0x10000; }
int f63() { return la < 0x10000; }
long f64() { return 2147483647L; }
int f65() { return 2147483647L; }
void f66() { la = 2147483647L; }
int f67(x) long x; { return x == 2147483647L; }
long f68(x) long x; { return x * 2147483647L; }
void f69() { ia = 2147483647L; }
unsigned long f70() { return 2147483647L; }
int f71() { return la < 2147483647L; }
long f72() { return -2147483648L; }
int f73() { return -2147483648L; }
void f74() { la = -2147483648L; }
int f75(x) long x; { return x == -2147483648L; }
long f76(x) long x; { return x * -2147483648L; }
void f77() { ia = -2147483648L; }
unsigned long f78() { return -2147483648L; }
int f79() { return la < -2147483648L; }
long f80() { return 0x7fffffff; }
int f81() { return 0x7fffffff; }
void f82() { la = 0x7fffffff; }
int f83(x) long x; { return x == 0x7fffffff; }
long f84(x) long x; { return x * 0x7fffffff; }
void f85() { ia = 0x7fffffff; }
unsigned long f86() { return 0x7fffffff; }
int f87() { return la < 0x7fffffff; }
long f88() { return 0xffffffffL; }
int f89() { return 0xffffffffL; }
void f90() { la = 0xffffffffL; }
int f91(x) long x; { return x == 0xffffffffL; }
long f92(x) long x; { return x * 0xffffffffL; }
void f93() { ia = 0xffffffffL; }
unsigned long f94() { return 0xffffffffL; }
int f95() { return la < 0xffffffffL; }
long f96() { return 32768; }
int f97() { return 32768; }
void f98() { la = 32768; }
int f99(x) long x; { return x == 32768; }
long f100(x) long x; { return x * 32768; }
void f101() { ia = 32768; }
unsigned long f102() { return 32768; }
int f103() { return la < 32768; }
long f104() { return -32768; }
int f105() { return -32768; }
void f106() { la = -32768; }
int f107(x) long x; { return x == -32768; }
long f108(x) long x; { return x * -32768; }
void f109() { ia = -32768; }
unsigned long f110() { return -32768; }
int f111() { return la < -32768; }
long f112() { return 0xFFFF; }
int f113() { return 0xFFFF; }
void f114() { la = 0xFFFF; }
int f115(x) long x; { return x == 0xFFFF; }
long f116(x) long x; { return x * 0xFFFF; }
void f117() { ia = 0xFFFF; }
unsigned long f118() { return 0xFFFF; }
int f119() { return la < 0xFFFF; }
long f120() { return 0x8000L; }
int f121() { return 0x8000L; }
void f122() { la = 0x8000L; }
int f123(x) long x; { return x == 0x8000L; }
long f124(x) long x; { return x * 0x8000L; }
void f125() { ia = 0x8000L; }
unsigned long f126() { return 0x8000L; }
int f127() { return la < 0x8000L; }
