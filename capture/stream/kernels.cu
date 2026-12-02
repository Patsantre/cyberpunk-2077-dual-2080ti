#include <cuda_runtime.h>
#include <cuda_fp16.h>
#include <stdint.h>
extern "C" __global__ void fingerprint(const uchar4* pixels, unsigned long long* result) {
 unsigned j=blockIdx.x*blockDim.x+threadIdx.x;
 if(j>=2048)return;
 unsigned x=(j*557u+53u)%2560, y=(j*233u+(j/37u)*151u+71u)%1440;
 uchar4 p=pixels[y*2560+x];unsigned rgb=p.x+256u*p.y+65536u*p.z;
 atomicXor(result,((uint64_t)(rgb+1)*(0x9e3779b97f4a7c15ull+2ull*j))^(uint64_t(rgb)<<(j%32)));
}
extern "C" __global__ void to_half(const uchar4* p, cudaSurfaceObject_t surface) {
 int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;
 if(x>=2560||y>=1440)return;
 uchar4 a=p[y*2560+x];
 ushort4 v=make_ushort4(__half_as_ushort(__float2half(a.z/255.f)),__half_as_ushort(__float2half(a.y/255.f)),__half_as_ushort(__float2half(a.x/255.f)),__half_as_ushort(__float2half(1.f)));
 surf2Dwrite(v,surface,x*8,y);
}
__device__ unsigned char byte(float x){return (unsigned char)fminf(255.f,fmaxf(0.f,x+.5f));}
extern "C" __global__ void to_nv12(cudaTextureObject_t image,unsigned char* out) {
 int x=2*(blockIdx.x*blockDim.x+threadIdx.x),y=2*(blockIdx.y*blockDim.y+threadIdx.y);
 if(x>=3840||y>=2160)return;
 float u=0,v=0;
 for(int j=0;j<2;j++)for(int i=0;i<2;i++){
  float4 a=tex2D<float4>(image,(x+i+.5f)/3840.f,(y+j+.5f)/2160.f);
  float l=.2126f*a.x+.7152f*a.y+.0722f*a.z;
  out[(y+j)*3840+x+i]=byte(16.f+219.f*l);u+=(a.z-l)/1.8556f;v+=(a.x-l)/1.5748f;
 }
 int off=3840*2160+y/2*3840+x;
 out[off]=byte(128.f+56.f*u);out[off+1]=byte(128.f+56.f*v);
}
