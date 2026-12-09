// SPDX-License-Identifier: GPL-3.0-or-later
// Progress hooks and the error sink shared by every bb-recomp build (moved out of bundle.cpp so the
// front-end-only build, BB_RECOMP_LLVM=OFF, links: scan, discover and census need no LLVM).
#include "progress.h"

#include <cstdarg>
#include <cstdio>
#include <mutex>
#include <string>

ProgressHooks g_progress;
std::atomic<int> g_bbrStopSignal {0};
namespace { std::mutex g_errMu; std::string g_lastError; }
void bbrError(const char* fmt, ...) {
  char b[2048];
  va_list a; va_start(a, fmt); vsnprintf(b, sizeof b, fmt, a); va_end(a);
  fprintf(stderr, "bb-recomp: %s\n", b);
  std::lock_guard<std::mutex> g(g_errMu);
  g_lastError = b;
}
std::string bbrLastError() { std::lock_guard<std::mutex> g(g_errMu); return g_lastError; }
