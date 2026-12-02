#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <dlfcn.h>
#include <cuda.h>
#include "../pci.h"
#include "NvFBC.h"
#include "nvEncodeAPI.h"
static double mono(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static void until(double when){struct timespec t={(time_t)when,(long)((when-(time_t)when)*1e9)};clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&t,NULL);}
#define F(call) do{NVFBCSTATUS e=(call);if(e){fprintf(stderr,"FBC %d %s %s\n",e,#call,api.nvFBCGetLastErrorStr?api.nvFBCGetLastErrorStr(handle):"");return 3;}}while(0)
#define E(call) do{NVENCSTATUS e=(call);if(e){fprintf(stderr,"NVENC %d %s\n",e,#call);return 4;}}while(0)
#define C(call) do{CUresult err=(call);if(err){fprintf(stderr,"CUDA %d %s\n",err,#call);return 5;}}while(0)
static volatile sig_atomic_t stopping;
static void stop_capture(int signal_number) {
    (void)signal_number;
    stopping = 1;
}
int main(int argc,char**argv){
 signal(SIGUSR1, stop_capture);
 if (argc != 4 || (strcmp(argv[1], "single") && strcmp(argv[1], "dual"))) {
     fprintf(stderr, "Usage: capture-native single|dual seconds output.hevc\n");
     return 1;
 }
 const int dual = strcmp(argv[1], "dual") == 0;
 const int seconds = atoi(argv[2]);
 if (seconds <= 0) return 1;
 FILE *clip = fopen(argv[3], "wb");
 if (!clip) { perror(argv[3]); return 1; }
 void *fbc=dlopen("libnvidia-fbc.so.1",RTLD_NOW),*enc=dlopen("libnvidia-encode.so.1",RTLD_NOW);if(!fbc||!enc){fprintf(stderr,"library %s\n",dlerror());return 2;}
 NVFBC_API_FUNCTION_LIST api={.dwVersion=NVFBC_VERSION};NVFBC_SESSION_HANDLE handle=0;
 CUdevice gpu;CUcontext context;C(cuInit(0));C(cuDeviceGetByPCIBusId(&gpu,render_pci()));C(cuDevicePrimaryCtxRetain(&context,gpu));C(cuCtxSetCurrent(context));
 PNVFBCCREATEINSTANCE make=(PNVFBCCREATEINSTANCE)dlsym(fbc,"NvFBCCreateInstance");F(make(&api));
 NVFBC_CREATE_HANDLE_PARAMS ch={.dwVersion=NVFBC_CREATE_HANDLE_PARAMS_VER};F(api.nvFBCCreateHandle(&handle,&ch));
 NVFBC_CREATE_CAPTURE_SESSION_PARAMS cs={.dwVersion=NVFBC_CREATE_CAPTURE_SESSION_PARAMS_VER,.eCaptureType=NVFBC_CAPTURE_SHARED_CUDA,.eTrackingType=NVFBC_TRACKING_SCREEN,.frameSize={2560,1440},.dwSamplingRateMs=8,.bPushModel=NVFBC_TRUE,.bAllowDirectCapture=NVFBC_TRUE};
 F(api.nvFBCCreateCaptureSession(handle,&cs));NVFBC_TOCUDA_SETUP_PARAMS set={.dwVersion=NVFBC_TOCUDA_SETUP_PARAMS_VER,.eBufferFormat=NVFBC_BUFFER_FORMAT_BGRA};F(api.nvFBCToCudaSetUp(handle,&set));
 NVFBC_FRAME_GRAB_INFO info={0};CUdeviceptr devptr=0;
 NVFBC_TOCUDA_GRAB_FRAME_PARAMS grab={.dwVersion=NVFBC_TOCUDA_GRAB_FRAME_PARAMS_VER,.dwFlags=NVFBC_TOCUDA_GRAB_FLAGS_NOWAIT_IF_NEW_FRAME_READY,.dwTimeoutMs=20,.pCUDADeviceBuffer=&devptr,.pFrameGrabInfo=&info};
 F(api.nvFBCToCudaGrabFrame(handle,&grab));fprintf(stderr,"CAPTURE %u %u bytes %u\n",info.dwWidth,info.dwHeight,info.dwByteSize);

 const uint32_t srcw=2560,srch=1440,w=3840,h=2160;
 const size_t srcbytes=(size_t)srcw*srch*4;
 if(info.dwWidth!=srcw || info.dwHeight!=srch || info.dwByteSize!=srcbytes)return 6;
 CUmodule sender_module; CUfunction send_frame; CUstream sender; CUdevice second; CUcontext encoder_ctx; CUstream transfers; CUmodule kernels; CUfunction upscale;
 if (dual) {
 C(cuDeviceGetByPCIBusId(&second,second_pci()));
 int peer=0;C(cuDeviceCanAccessPeer(&peer,second,gpu));if(!peer)return 7;
 C(cuDevicePrimaryCtxRetain(&encoder_ctx,second));
 C(cuCtxSetCurrent(context)); C(cuCtxEnablePeerAccess(encoder_ctx,0));
 C(cuModuleLoad(&sender_module,"scale.ptx")); C(cuModuleGetFunction(&send_frame,sender_module,"send_frame"));
 C(cuStreamCreate(&sender,CU_STREAM_NON_BLOCKING));
 C(cuCtxSetCurrent(encoder_ctx)); C(cuCtxEnablePeerAccess(context,0));
 } else {
     encoder_ctx = context;
 }
 C(cuStreamCreate(&transfers,CU_STREAM_NON_BLOCKING));
 CUdeviceptr source; C(cuMemAlloc(&source,srcbytes));
 CUDA_RESOURCE_DESC resource={0}; resource.resType=CU_RESOURCE_TYPE_PITCH2D;
 resource.res.pitch2D.devPtr=source; resource.res.pitch2D.format=CU_AD_FORMAT_UNSIGNED_INT8;
 resource.res.pitch2D.numChannels=4; resource.res.pitch2D.width=srcw;
 resource.res.pitch2D.height=srch; resource.res.pitch2D.pitchInBytes=srcw*4;
 CUDA_TEXTURE_DESC filter={0}; filter.addressMode[0]=CU_TR_ADDRESS_MODE_CLAMP;
 filter.addressMode[1]=CU_TR_ADDRESS_MODE_CLAMP; filter.filterMode=CU_TR_FILTER_MODE_LINEAR;
 filter.flags=CU_TRSF_NORMALIZED_COORDINATES;
 CUtexObject tex;C(cuTexObjectCreate(&tex,&resource,&filter,NULL));
 C(cuModuleLoad(&kernels,"scale.ptx")); C(cuModuleGetFunction(&upscale,kernels,"upscale"));
 fprintf(stderr, "ROUTE capture=GPU0:2560x1440:BGRA transfer=%s scaler_and_NVENC=%s:4K_HEVC\n",
         dual ? "peer-kernel" : "local-D2D", dual ? "GPU1" : "GPU0");

 C(cuCtxSetCurrent(encoder_ctx));CUdeviceptr staging;C(cuMemAlloc(&staging,w*h*3/2));
 NV_ENCODE_API_FUNCTION_LIST nv={.version=NV_ENCODE_API_FUNCTION_LIST_VER};typedef NVENCSTATUS (*init_f)(NV_ENCODE_API_FUNCTION_LIST*);E(((init_f)dlsym(enc,"NvEncodeAPICreateInstance"))(&nv));
 void *en=NULL;NV_ENC_OPEN_ENCODE_SESSION_EX_PARAMS op={.version=NV_ENC_OPEN_ENCODE_SESSION_EX_PARAMS_VER,.deviceType=NV_ENC_DEVICE_TYPE_CUDA,.device=encoder_ctx,.apiVersion=NVENCAPI_VERSION};E(nv.nvEncOpenEncodeSessionEx(&op,&en));
 NV_ENC_PRESET_CONFIG pc={.version=NV_ENC_PRESET_CONFIG_VER};pc.presetCfg.version=NV_ENC_CONFIG_VER;
 E(nv.nvEncGetEncodePresetConfigEx(en,NV_ENC_CODEC_HEVC_GUID,NV_ENC_PRESET_P2_GUID,NV_ENC_TUNING_INFO_ULTRA_LOW_LATENCY,&pc));NV_ENC_CONFIG cfg=pc.presetCfg;cfg.gopLength=120;cfg.frameIntervalP=1;cfg.rcParams.rateControlMode=NV_ENC_PARAMS_RC_CBR;cfg.rcParams.averageBitRate=60000000;cfg.rcParams.maxBitRate=60000000;cfg.rcParams.vbvBufferSize=1000000;cfg.rcParams.enableLookahead=0;cfg.encodeCodecConfig.hevcConfig.idrPeriod=120;cfg.encodeCodecConfig.hevcConfig.repeatSPSPPS=1;
 NV_ENC_INITIALIZE_PARAMS ip={.version=NV_ENC_INITIALIZE_PARAMS_VER,.encodeGUID=NV_ENC_CODEC_HEVC_GUID,.presetGUID=NV_ENC_PRESET_P2_GUID,.encodeWidth=w,.encodeHeight=h,.darWidth=w,.darHeight=h,.frameRateNum=60,.frameRateDen=1,.enablePTD=1,.encodeConfig=&cfg,.maxEncodeWidth=w,.maxEncodeHeight=h,.tuningInfo=NV_ENC_TUNING_INFO_ULTRA_LOW_LATENCY};E(nv.nvEncInitializeEncoder(en,&ip));
 NV_ENC_REGISTER_RESOURCE rr={.version=NV_ENC_REGISTER_RESOURCE_VER,.resourceType=NV_ENC_INPUT_RESOURCE_TYPE_CUDADEVICEPTR,.width=w,.height=h,.pitch=w,.resourceToRegister=(void*)(uintptr_t)staging,.bufferFormat=NV_ENC_BUFFER_FORMAT_NV12,.bufferUsage=NV_ENC_INPUT_IMAGE};E(nv.nvEncRegisterResource(en,&rr));
 NV_ENC_CREATE_BITSTREAM_BUFFER bs={.version=NV_ENC_CREATE_BITSTREAM_BUFFER_VER};E(nv.nvEncCreateBitstreamBuffer(en,&bs));
 double t0=mono(),deadline=t0;uint32_t ix=0;
 fprintf(stderr, "READY %.8f\n", t0);
 while(!stopping && mono()-t0<seconds){
  until(deadline);
  C(cuCtxSetCurrent(context)); double a=mono();F(api.nvFBCToCudaGrabFrame(handle,&grab));double b=mono();
  if(info.dwWidth!=srcw || info.dwHeight!=srch || info.dwByteSize!=srcbytes)return 8;
  C(cuCtxSetCurrent(context));
  if (dual) {
      void *copy_args[] = {&devptr, &source};
      C(cuLaunchKernel(send_frame, 3600,1,1, 256,1,1, 0, sender, copy_args, NULL));
      C(cuStreamSynchronize(sender));
      C(cuCtxSetCurrent(encoder_ctx));
  } else {
      C(cuMemcpyDtoDAsync(source, devptr, srcbytes, transfers));
  }
  void* args[]={&tex,&staging};
  C(cuLaunchKernel(upscale,120,68,1,16,16,1,0,transfers,args,NULL));
  C(cuStreamSynchronize(transfers));
  NV_ENC_MAP_INPUT_RESOURCE map={.version=NV_ENC_MAP_INPUT_RESOURCE_VER,.registeredResource=rr.registeredResource};E(nv.nvEncMapInputResource(en,&map));double c=mono();
  NV_ENC_PIC_PARAMS pic={.version=NV_ENC_PIC_PARAMS_VER,.inputWidth=w,.inputHeight=h,.inputPitch=w,.frameIdx=ix,.inputTimeStamp=ix,.inputBuffer=map.mappedResource,.outputBitstream=bs.bitstreamBuffer,.bufferFmt=NV_ENC_BUFFER_FORMAT_NV12,.pictureStruct=NV_ENC_PIC_STRUCT_FRAME};E(nv.nvEncEncodePicture(en,&pic));
  NV_ENC_LOCK_BITSTREAM lock={.version=NV_ENC_LOCK_BITSTREAM_VER,.outputBitstream=bs.bitstreamBuffer};E(nv.nvEncLockBitstream(en,&lock));double end=mono();
  if (fwrite(lock.bitstreamBufferPtr, 1, lock.bitstreamSizeInBytes, clip) != lock.bitstreamSizeInBytes) { perror("HEVC write"); return 9; }
  printf("%u %.8f %.8f %.8f %.8f %u %u %u\n",ix,a,b,c,end,info.dwCurrentFrame,info.bIsNewFrame,lock.bitstreamSizeInBytes);
  E(nv.nvEncUnlockBitstream(en,bs.bitstreamBuffer));E(nv.nvEncUnmapInputResource(en,map.mappedResource));ix++;deadline+=1.0/60;if(deadline<end-.017)deadline=end;
 }
 if (fclose(clip)) { perror("HEVC close"); return 9; }
 nv.nvEncUnregisterResource(en,rr.registeredResource);nv.nvEncDestroyBitstreamBuffer(en,bs.bitstreamBuffer);nv.nvEncDestroyEncoder(en);cuMemFree(staging);

 fprintf(stderr,"FRAMES %u PEER_BYTES %llu\n",ix,dual ? (unsigned long long)srcbytes*ix : 0ULL);
 C(cuTexObjectDestroy(tex));C(cuMemFree(source));C(cuModuleUnload(kernels));
 C(cuStreamDestroy(transfers));
 if (dual) {
     C(cuCtxDisablePeerAccess(context));
     C(cuCtxSetCurrent(context));
     C(cuStreamDestroy(sender));
     C(cuModuleUnload(sender_module));
     C(cuCtxDisablePeerAccess(encoder_ctx));
 }
 NVFBC_DESTROY_CAPTURE_SESSION_PARAMS ds={.dwVersion=NVFBC_DESTROY_CAPTURE_SESSION_PARAMS_VER};api.nvFBCDestroyCaptureSession(handle,&ds);
 NVFBC_DESTROY_HANDLE_PARAMS dh={.dwVersion=NVFBC_DESTROY_HANDLE_PARAMS_VER};api.nvFBCDestroyHandle(handle,&dh);return 0;
}
