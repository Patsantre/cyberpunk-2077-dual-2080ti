#include <stdint.h>
#include <cuda_runtime.h>

__device__ unsigned char quantize(float value) {
    return (unsigned char)fminf(255.f, fmaxf(0.f, value + .5f));
}

// Each thread produces the four luma samples and the interleaved chroma
// sample for one NV12 2x2 block. The BGRA texture is sampled bilinearly.
extern "C" __global__ void upscale(cudaTextureObject_t source, unsigned char* output) {
    const int x = 2 * (blockIdx.x * blockDim.x + threadIdx.x);
    const int y = 2 * (blockIdx.y * blockDim.y + threadIdx.y);
    if (x >= 3840 || y >= 2160) return;
    float cb = 0.f, cr = 0.f;
    for (int j = 0; j < 2; ++j) {
        for (int i = 0; i < 2; ++i) {
            float4 p = tex2D<float4>(source, (x+i+.5f)/3840.f, (y+j+.5f)/2160.f);
            const float luma = .2126f*p.z + .7152f*p.y + .0722f*p.x;
            output[(y+j)*3840+x+i] = quantize(16.f + 219.f*luma);
            cb += (p.x-luma)/1.8556f;
            cr += (p.z-luma)/1.5748f;
        }
    }
    const int uv = 3840*2160 + (y/2)*3840 + x;
    output[uv] = quantize(128.f + 56.f*cb);
    output[uv+1] = quantize(128.f + 56.f*cr);
}

// The display driver owns the local NvFBC surface. Read it on its owning GPU.
// Store directly into the peer-mapped GPU1 allocation (16 bytes per thread).
extern "C" __global__ void send_frame(const uint4* display, uint4* peer) {
    const unsigned i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i < 2560u * 1440u / 4u) peer[i] = display[i];
}
