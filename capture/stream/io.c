#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <dlfcn.h>
#include <cuda.h>
#include "NvFBC.h"
#include "nvEncodeAPI.h"
static double mono(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static void until(double when){struct timespec t={(time_t)when,(long)((when-(time_t)when)*1e9)};clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&t,NULL);}
#define F(call) do{NVFBCSTATUS e=(call);if(e){fprintf(stderr,"FBC %d %s %s\n",e,#call,api.nvFBCGetLastErrorStr?api.nvFBCGetLastErrorStr(handle):"");return 3;}}while(0)
#define E(call) do{NVENCSTATUS e=(call);if(e){fprintf(stderr,"NVENC %d %s\n",e,#call);return 4;}}while(0)
#define C(call) do{CUresult err=(call);if(err){fprintf(stderr,"CUDA %d %s\n",err,#call);return 5;}}while(0)

static NVFBC_API_FUNCTION_LIST api;static NVFBC_SESSION_HANDLE handle;static NVFBC_TOCUDA_GRAB_FRAME_PARAMS grab;static NVFBC_FRAME_GRAB_INFO info;static CUdeviceptr devptr;
int open_capture(void){
 void *fbc=dlopen("libnvidia-fbc.so.1",RTLD_NOW);if(!fbc)return 2;
 api.dwVersion=NVFBC_VERSION;
 PNVFBCCREATEINSTANCE make=(PNVFBCCREATEINSTANCE)dlsym(fbc,"NvFBCCreateInstance");F(make(&api));
 NVFBC_CREATE_HANDLE_PARAMS ch={.dwVersion=NVFBC_CREATE_HANDLE_PARAMS_VER};F(api.nvFBCCreateHandle(&handle,&ch));
 NVFBC_CREATE_CAPTURE_SESSION_PARAMS cs={.dwVersion=NVFBC_CREATE_CAPTURE_SESSION_PARAMS_VER,.eCaptureType=NVFBC_CAPTURE_SHARED_CUDA,.eTrackingType=NVFBC_TRACKING_SCREEN,.frameSize={2560,1440},.dwSamplingRateMs=8,.bPushModel=NVFBC_TRUE,.bAllowDirectCapture=NVFBC_TRUE};
 F(api.nvFBCCreateCaptureSession(handle,&cs));NVFBC_TOCUDA_SETUP_PARAMS set={.dwVersion=NVFBC_TOCUDA_SETUP_PARAMS_VER,.eBufferFormat=NVFBC_BUFFER_FORMAT_BGRA};F(api.nvFBCToCudaSetUp(handle,&set));
 grab=(NVFBC_TOCUDA_GRAB_FRAME_PARAMS){.dwVersion=NVFBC_TOCUDA_GRAB_FRAME_PARAMS_VER,.dwFlags=NVFBC_TOCUDA_GRAB_FLAGS_NOWAIT_IF_NEW_FRAME_READY,.dwTimeoutMs=20,.pCUDADeviceBuffer=&devptr,.pFrameGrabInfo=&info};
 F(api.nvFBCToCudaGrabFrame(handle,&grab));fprintf(stderr,"CAPTURE %u %u bytes %u\n",info.dwWidth,info.dwHeight,info.dwByteSize);
 return (info.dwWidth==2560 && info.dwHeight==1440 && info.dwByteSize==2560u*1440*4)?0:6;
}
int next_capture(CUdeviceptr *p){F(api.nvFBCToCudaGrabFrame(handle,&grab));*p=devptr;return 0;}

static NV_ENCODE_API_FUNCTION_LIST nv;static void *en;static NV_ENC_REGISTERED_PTR regs[8];static NV_ENC_OUTPUT_PTR bs;
int open_encoder(CUcontext context,CUdeviceptr *slots){
 void *enc=dlopen("libnvidia-encode.so.1",RTLD_NOW);if(!enc)return 2;uint32_t w=3840,h=2160;
 nv.version=NV_ENCODE_API_FUNCTION_LIST_VER;typedef NVENCSTATUS (*init_f)(NV_ENCODE_API_FUNCTION_LIST*);E(((init_f)dlsym(enc,"NvEncodeAPICreateInstance"))(&nv));
 NV_ENC_OPEN_ENCODE_SESSION_EX_PARAMS op={.version=NV_ENC_OPEN_ENCODE_SESSION_EX_PARAMS_VER,.deviceType=NV_ENC_DEVICE_TYPE_CUDA,.device=context,.apiVersion=NVENCAPI_VERSION};E(nv.nvEncOpenEncodeSessionEx(&op,&en));
 NV_ENC_PRESET_CONFIG pc={.version=NV_ENC_PRESET_CONFIG_VER};pc.presetCfg.version=NV_ENC_CONFIG_VER;
 E(nv.nvEncGetEncodePresetConfigEx(en,NV_ENC_CODEC_HEVC_GUID,NV_ENC_PRESET_P2_GUID,NV_ENC_TUNING_INFO_ULTRA_LOW_LATENCY,&pc));NV_ENC_CONFIG cfg=pc.presetCfg;cfg.gopLength=120;cfg.frameIntervalP=1;cfg.rcParams.rateControlMode=NV_ENC_PARAMS_RC_CBR;cfg.rcParams.averageBitRate=60000000;cfg.rcParams.maxBitRate=60000000;cfg.rcParams.vbvBufferSize=1000000;cfg.rcParams.enableLookahead=0;cfg.encodeCodecConfig.hevcConfig.idrPeriod=120;cfg.encodeCodecConfig.hevcConfig.repeatSPSPPS=1;
 NV_ENC_INITIALIZE_PARAMS ip={.version=NV_ENC_INITIALIZE_PARAMS_VER,.encodeGUID=NV_ENC_CODEC_HEVC_GUID,.presetGUID=NV_ENC_PRESET_P2_GUID,.encodeWidth=w,.encodeHeight=h,.darWidth=w,.darHeight=h,.frameRateNum=60,.frameRateDen=1,.enablePTD=1,.encodeConfig=&cfg,.maxEncodeWidth=w,.maxEncodeHeight=h,.tuningInfo=NV_ENC_TUNING_INFO_ULTRA_LOW_LATENCY};E(nv.nvEncInitializeEncoder(en,&ip));
for(int i=0;i<8;i++){
 NV_ENC_REGISTER_RESOURCE rr={.version=NV_ENC_REGISTER_RESOURCE_VER,.resourceType=NV_ENC_INPUT_RESOURCE_TYPE_CUDADEVICEPTR,.width=w,.height=h,.pitch=w,.resourceToRegister=(void*)(uintptr_t)slots[i],.bufferFormat=NV_ENC_BUFFER_FORMAT_NV12,.bufferUsage=NV_ENC_INPUT_IMAGE};E(nv.nvEncRegisterResource(en,&rr));
 regs[i]=rr.registeredResource;
}
 NV_ENC_CREATE_BITSTREAM_BUFFER out={.version=NV_ENC_CREATE_BITSTREAM_BUFFER_VER};E(nv.nvEncCreateBitstreamBuffer(en,&out));
 bs=out.bitstreamBuffer;return 0;}

int encode_one(unsigned ix,int slot,FILE *clip,double input,double available,double *finished){
 uint32_t w=3840,h=2160;double c=mono();
  NV_ENC_MAP_INPUT_RESOURCE map={.version=NV_ENC_MAP_INPUT_RESOURCE_VER,.registeredResource=regs[slot]};E(nv.nvEncMapInputResource(en,&map));
  NV_ENC_PIC_PARAMS pic={.version=NV_ENC_PIC_PARAMS_VER,.inputWidth=w,.inputHeight=h,.inputPitch=w,.frameIdx=ix,.inputTimeStamp=ix,.inputBuffer=map.mappedResource,.outputBitstream=bs,.bufferFmt=NV_ENC_BUFFER_FORMAT_NV12,.pictureStruct=NV_ENC_PIC_STRUCT_FRAME};E(nv.nvEncEncodePicture(en,&pic));
  NV_ENC_LOCK_BITSTREAM lock={.version=NV_ENC_LOCK_BITSTREAM_VER,.outputBitstream=bs};E(nv.nvEncLockBitstream(en,&lock));double end=mono();

 if(clip && fwrite(lock.bitstreamBufferPtr,1,lock.bitstreamSizeInBytes,clip) != lock.bitstreamSizeInBytes){perror("HEVC write");return 5;}
 printf("%u %.8f %.8f %.8f %.8f %u %u %u\n",ix,input,available,c,end,ix/2,ix%2,lock.bitstreamSizeInBytes);
 E(nv.nvEncUnlockBitstream(en,bs));E(nv.nvEncUnmapInputResource(en,map.mappedResource));*finished=end;return 0;
}