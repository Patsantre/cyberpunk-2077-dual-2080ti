#include <cuda.h>
#include <vulkan/vulkan.h>
#include "lsfg_3_1p.hpp"
#include <cstdio>
#include <string>
#include "../pci.h"
#include <algorithm>
#include <cerrno>
#include <csignal>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <ctime>
#include <cmath>
#include <mutex>
#include <condition_variable>
#include <thread>
#include <vector>
#include <dlfcn.h>
#include <unistd.h>
extern "C" {
int bootstrap(const char* processor_uuid);int external_semfd(int);extern int imagefds[3];extern CUsurfObject surfaces[3];extern CUtexObject textures[3];extern CUexternalSemaphore external_sems[2];
int open_capture();int next_capture(CUdeviceptr*);int open_encoder(CUcontext,CUdeviceptr*);int encode_one(unsigned,int,FILE*,double,double,double*);
}
static double now(){timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1.e-9;}
static void until(double t){timespec ts{(time_t)t,(long)((t-(time_t)t)*1.e9)};clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&ts,nullptr);}
static void check(CUresult r,const char*fn){if(r!=CUDA_SUCCESS){const char*e;cuGetErrorName(r,&e);fprintf(stderr,"CUDA %s: %s\n",fn,e);_Exit(3);}}
#define C(e) check((e),#e)
constexpr size_t rawsize=2560ull*1440*4, nvsize=3840ull*2160*3/2;
struct Slot{double due,input;bool ready=false;};
CUcontext ctx[2];CUstream st[2];CUdeviceptr slots[8];Slot items[8];std::mutex mx;std::condition_variable cv;bool done=false;
static void select(unsigned id){C(cuCtxSetCurrent(ctx[id]));}
static CUdeviceptr alloc(size_t n){CUdeviceptr p;C(cuMemAlloc(&p,n));return p;}
static volatile sig_atomic_t stop_requested = 0;
static void stop_capture(int) { stop_requested = 1; }
int main(int argc,char**argv){
 std::signal(SIGUSR1, stop_capture);
 if (argc != 4) {
  fprintf(stderr, "usage: %s single|link|ram seconds clip.hevc|-\n", argv[0]);
  return 2;
 }
 const bool single = strcmp(argv[1], "single") == 0;
 const bool peer = strcmp(argv[1], "link") == 0;
 const bool ram = strcmp(argv[1], "ram") == 0;
 char *last = nullptr;
 errno = 0;
 const long secs = strtol(argv[2], &last, 10);
 if ((!single && !peer && !ram) || errno || last == argv[2] || *last || secs <= 0) return 2;
 FILE *clip = nullptr;
 if (strcmp(argv[3], "-") != 0 && !(clip = fopen(argv[3], "wb"))) {
  perror(argv[3]);
  return 2;
 }
 const char *render_bus = render_pci();
 const char *processing_bus = single ? render_bus : second_pci();
 CUdevice devices[2];
 C(cuInit(0));
 for (int i = 0; i < 2; i++) {
  C(cuDeviceGetByPCIBusId(&devices[i], i == 0 ? render_bus : processing_bus));
  C(cuDevicePrimaryCtxRetain(&ctx[i], devices[i]));
  select(i);
  C(cuStreamCreate(&st[i], CU_STREAM_NON_BLOCKING));
 }
 if (peer) {
  for (int i = 0; i < 2; i++) {
   int supported = 0;
   C(cuDeviceCanAccessPeer(&supported, devices[i], devices[1-i]));
   if (!supported) { fprintf(stderr, "Peer access unavailable, direction %d\n", i); return 3; }
   select(i);
   C(cuCtxEnablePeerAccess(ctx[1-i], 0));
  }
 }
 CUuuid processor_uuid;
 C(cuDeviceGetUuid(&processor_uuid, devices[1]));
 select(0);
 setenv("DISABLE_LSFG", "1", 1);
 unsetenv("DRI_PRIME");
 if (open_capture()) return 7;
 std::string prime = processing_bus;
 std::replace(prime.begin(), prime.end(), ':', '_');
 std::replace(prime.begin(), prime.end(), '.', '_');
 prime = "pci-" + prime + "!";
 setenv("DRI_PRIME", prime.c_str(), 1);
 unsetenv("DISABLE_LSFG");
 select(1);
 const int bootstrap_status = bootstrap(processor_uuid.bytes);
 if (bootstrap_status) { fprintf(stderr, "Vulkan bootstrap failed %d\n", bootstrap_status); return 4; }
 select(1);
 void *ls=dlopen("liblsfg-vk.so",RTLD_NOW|RTLD_NOLOAD);if(!ls){fprintf(stderr,"LSFG missing: %s\n",dlerror());return 5;}
 auto create=(decltype(&LSFG_3_1P::createContext))dlsym(ls,"_ZN9LSFG_3_1P13createContextEiiRKSt6vectorIiSaIiEE10VkExtent2D8VkFormat");
 auto present=(decltype(&LSFG_3_1P::presentContext))dlsym(ls,"_ZN9LSFG_3_1P14presentContextEiiRKSt6vectorIiSaIiEE");if(!create||!present)return 6;
 int id=create(imagefds[0],imagefds[1],{imagefds[2]},VkExtent2D{2560,1440},VK_FORMAT_R16G16B16A16_SFLOAT);
 select(1);CUdeviceptr raw=alloc(rawsize),nv=alloc(nvsize);CUmodule mod;CUfunction half,convert;
 C(cuModuleLoad(&mod,"kernels.ptx"));C(cuModuleGetFunction(&half,mod,"to_half"));C(cuModuleGetFunction(&convert,mod,"to_nv12"));
 select(0);CUmodule mod0;CUfunction hash;C(cuModuleLoad(&mod0,"kernels.ptx"));C(cuModuleGetFunction(&hash,mod0,"fingerprint"));CUdeviceptr signature=alloc(8);
 for(auto& slot:slots)slot=alloc(nvsize);
 void *host = nullptr;
 if (ram) C(cuMemHostAlloc(&host, rawsize, CU_MEMHOSTALLOC_PORTABLE));
 auto transfer = [&](int dst, CUdeviceptr to, CUdeviceptr from, size_t bytes) {
  if (ram) {
   select(1-dst);
   C(cuMemcpyDtoHAsync(host, from, bytes, st[1-dst]));
   C(cuStreamSynchronize(st[1-dst]));
  }
  select(dst);
  if (single) C(cuMemcpyDtoDAsync(to, from, bytes, st[dst]));
  if (peer) C(cuMemcpyPeerAsync(to, ctx[dst], from, ctx[1-dst], bytes, st[dst]));
  if (ram) C(cuMemcpyHtoDAsync(to, host, bytes, st[dst]));
  C(cuStreamSynchronize(st[dst]));
 };
 select(0);setenv("DISABLE_LSFG","1",1);unsetenv("DRI_PRIME");if(open_encoder(ctx[0],slots))_Exit(7);
 fprintf(stderr,"READY mode=%s capture=%s processing=%s encoder=%s source=BGRA 2560x1440 output=NV12 3840x2160 LSFG context=%d\n",argv[1],render_bus,processing_bus,render_bus,id);fflush(stderr);
 std::thread encoder([&]{select(0);for(unsigned j=0;;j++){int i=j%8;std::unique_lock<std::mutex>lk(mx);cv.wait(lk,[&]{return items[i].ready||done;});if(!items[i].ready)break;auto s=items[i];lk.unlock();until(s.due);double available=now(),finished;if(encode_one(j,i,clip,s.input,available,&finished))_Exit(8);lk.lock();items[i].ready=false;lk.unlock();cv.notify_all();}});
 uint64_t prior=0;unsigned frame=0,dups=0;double t0=now();
 while(!stop_requested && now()-t0<secs){
  select(0);CUdeviceptr src;if(next_capture(&src))_Exit(9);select(0);double captured=now();C(cuMemsetD8Async(signature,0,8,st[0]));void*ha[]={&src,&signature};
  C(cuLaunchKernel(hash,8,1,1,256,1,1,0,st[0],ha,nullptr));uint64_t h;C(cuStreamSynchronize(st[0]));C(cuMemcpyDtoH(&h,signature,8));
  if(frame&&h==prior){dups++;continue;}prior=h;
  transfer(1,raw,src,rawsize);unsigned idx=frame%2;void*pa[]={&raw,&surfaces[idx]};C(cuLaunchKernel(half,160,90,1,16,16,1,0,st[1],pa,nullptr));
  CUDA_EXTERNAL_SEMAPHORE_SIGNAL_PARAMS signal{};C(cuSignalExternalSemaphoresAsync(&external_sems[0],&signal,1,st[1]));
  present(id,external_semfd(0),{external_semfd(1)});select(1);
  CUDA_EXTERNAL_SEMAPHORE_WAIT_PARAMS wait{};C(cuWaitExternalSemaphoresAsync(&external_sems[1],&wait,1,st[1]));
  for(unsigned part=0;part<2;part++){
   int i=(2*frame+part)%8;{std::unique_lock<std::mutex>lk(mx);cv.wait(lk,[&]{return !items[i].ready;});}
   select(1);int image=part?idx:2;void*args[]={&textures[image],&nv};C(cuLaunchKernel(convert,120,68,1,16,16,1,0,st[1],args,nullptr));C(cuStreamSynchronize(st[1]));
   transfer(0,slots[i],nv,nvsize);
   double due=std::max(now(),captured+.007+part/60.);
   {std::lock_guard<std::mutex>lk(mx);items[i]={due,captured,true};}cv.notify_all();
  }frame++;
 }
 {std::lock_guard<std::mutex>lk(mx);done=true;}cv.notify_all();encoder.join();if (clip && fclose(clip)) { perror("HEVC close"); return 8; }fprintf(stderr,"FINISHED originals=%u duplicates_skipped=%u seconds=%.3f\n",frame,dups,now()-t0);fflush(nullptr);_Exit(0);
}
