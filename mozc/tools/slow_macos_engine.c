// 起動中の打鍵を検査する。open だけを遅らせ、変換は配布用エンジンに任せる。
#include "asteria_engine.h"

#include <dlfcn.h>
#include <stdio.h>
#include <unistd.h>

AsteriaEngine* asteria_engine_open(const char* dict, const char* models,
                                   const char* runtime, const char* tier,
                                   int gpu, const char* history, int defaults) {
  __typeof__(&asteria_engine_open) open_engine =
      dlsym(RTLD_NEXT, "asteria_engine_open");
  if (!open_engine) return NULL;
  fprintf(stderr, "test open delay 2000ms\n");
  usleep(2000000);
  return open_engine(dict, models, runtime, tier, gpu, history, defaults);
}
