#define VK_USE_PLATFORM_WAYLAND_KHR
#include <vulkan/vulkan.h>
#include <wayland-client.h>
#include "xdg-stage.h"
#include "wp-stage.h"
#include "viewport.h"
static struct wp_viewporter *viewporter;
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <errno.h>

#define VK(x) do {VkResult _r=(x);if (_r!=VK_SUCCESS && _r!=VK_SUBOPTIMAL_KHR){fprintf(stderr,"ERROR %s = %d\n",#x,_r);return 2;}} while(0)
#define W 2560
#define H 1440
static struct wl_compositor* comp;static struct xdg_wm_base* wm;static struct wp_presentation* pres;static int configured;
static void reg(void *data,struct wl_registry*r,uint32_t id,const char*n,uint32_t ver){
 if(!strcmp(n,"wp_viewporter"))viewporter=wl_registry_bind(r,id,&wp_viewporter_interface,1);
 if(!strcmp(n,"wl_compositor"))comp=wl_registry_bind(r,id,&wl_compositor_interface,3);
 if(!strcmp(n,"xdg_wm_base"))wm=wl_registry_bind(r,id,&xdg_wm_base_interface,1);
 if(!strcmp(n,"wp_presentation"))pres=wl_registry_bind(r,id,&wp_presentation_interface,1);
}
static void rem(void*a,struct wl_registry*b,uint32_t c){}
static void ping(void*a,struct xdg_wm_base*b,uint32_t c){xdg_wm_base_pong(b,c);}
static void conf(void*a,struct xdg_surface*s,uint32_t serial){xdg_surface_ack_configure(s,serial);configured=1;}
static void tconf(void*a,struct xdg_toplevel*t,int32_t w,int32_t h,struct wl_array*state){}
static void tclose(void*a,struct xdg_toplevel*t){_exit(0);}
static double now(void){struct timespec s;clock_gettime(CLOCK_MONOTONIC,&s);return s.tv_sec+s.tv_nsec*1e-9;}
static int recvframe(uint8_t*p,size_t n){while(n){ssize_t s=read(0,p,n);if(s==0)return 0;if(s<0){if(errno==EINTR)continue;return 0;}n-=s;p+=s;}return 1;}
#include "resources.inc"
int bootstrap(const char *processor_uuid){
 struct wl_display*d=wl_display_connect(NULL);if(!d)return 2;struct wl_registry*r=wl_display_get_registry(d);
 const struct wl_registry_listener rl={reg,rem};wl_registry_add_listener(r,&rl,NULL);wl_display_roundtrip(d);if(!comp||!wm||!pres)return 3;
 const struct xdg_wm_base_listener xl={ping};xdg_wm_base_add_listener(wm,&xl,NULL);
 struct wl_surface*s=wl_compositor_create_surface(comp);if(!viewporter)return 7; struct wp_viewport *vp=wp_viewporter_get_viewport(viewporter,s);wp_viewport_set_destination(vp,3840,2160);fprintf(stderr,"VIEWPORT 3840 2160\n");struct xdg_surface*xs=xdg_wm_base_get_xdg_surface(wm,s);const struct xdg_surface_listener xsl={conf};xdg_surface_add_listener(xs,&xsl,NULL);
 struct xdg_toplevel*t=xdg_surface_get_toplevel(xs);const struct xdg_toplevel_listener tl={tconf,tclose};xdg_toplevel_add_listener(t,&tl,NULL);xdg_toplevel_set_title(t,"LSFG benchmark");wl_surface_commit(s);
 while(!configured)if(wl_display_dispatch(d)<0)return 3;
 const char*ex[]={"VK_KHR_surface","VK_KHR_wayland_surface"};VkInstance in;
 VkApplicationInfo app={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.pApplicationName="Frame latency test",.apiVersion=VK_API_VERSION_1_2};
 VkInstanceCreateInfo ic={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&app,.enabledExtensionCount=2,.ppEnabledExtensionNames=ex};VK(vkCreateInstance(&ic,0,&in));
 VkSurfaceKHR surface;VkWaylandSurfaceCreateInfoKHR wi={.sType=VK_STRUCTURE_TYPE_WAYLAND_SURFACE_CREATE_INFO_KHR,.display=d,.surface=s};VK(vkCreateWaylandSurfaceKHR(in,&wi,0,&surface));
 uint32_t n=8;VkPhysicalDevice ps[8],p=VK_NULL_HANDLE;VK(vkEnumeratePhysicalDevices(in,&n,ps));
 for(unsigned i=0;i<n;i++){VkPhysicalDeviceIDProperties id={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ID_PROPERTIES};VkPhysicalDeviceProperties2 pp={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,.pNext=&id};vkGetPhysicalDeviceProperties2(ps[i],&pp);if(!memcmp(id.deviceUUID,processor_uuid,VK_UUID_SIZE)){p=ps[i];break;}}
 if(!p)return 4;
 uint32_t nq=0;vkGetPhysicalDeviceQueueFamilyProperties(p,&nq,0);VkQueueFamilyProperties qp[nq];vkGetPhysicalDeviceQueueFamilyProperties(p,&nq,qp);unsigned family=0;
 for(;family<nq;family++){VkBool32 ok=0;VK(vkGetPhysicalDeviceSurfaceSupportKHR(p,family,surface,&ok));if(ok&&(qp[family].queueFlags&VK_QUEUE_GRAPHICS_BIT))break;}if(family==nq)return 5;
 float pr=1;VkDeviceQueueCreateInfo qc={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueFamilyIndex=family,.queueCount=1,.pQueuePriorities=&pr};const char*swapExt[]={"VK_KHR_swapchain","VK_KHR_external_memory_fd","VK_KHR_external_semaphore_fd"};
 VkDeviceCreateInfo dc={.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.queueCreateInfoCount=1,.pQueueCreateInfos=&qc,.enabledExtensionCount=3,.ppEnabledExtensionNames=swapExt};VkDevice device;VK(vkCreateDevice(p,&dc,0,&device));VkQueue q;vkGetDeviceQueue(device,family,0,&q);
 VkSurfaceCapabilitiesKHR caps;VK(vkGetPhysicalDeviceSurfaceCapabilitiesKHR(p,surface,&caps));uint32_t nf=0;VK(vkGetPhysicalDeviceSurfaceFormatsKHR(p,surface,&nf,0));VkSurfaceFormatKHR fm[nf];VK(vkGetPhysicalDeviceSurfaceFormatsKHR(p,surface,&nf,fm));uint32_t idx=0;
 for(;idx<nf;idx++)if(fm[idx].format==VK_FORMAT_B8G8R8A8_UNORM||fm[idx].format==VK_FORMAT_B8G8R8A8_SRGB)break;if(idx==nf)return 5;
 VkSwapchainCreateInfoKHR sc={.sType=VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR,.surface=surface,.minImageCount=caps.minImageCount,.imageFormat=fm[idx].format,.imageColorSpace=fm[idx].colorSpace,.imageExtent={W,H},.imageArrayLayers=1,.imageUsage=VK_IMAGE_USAGE_TRANSFER_DST_BIT|VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT,.imageSharingMode=VK_SHARING_MODE_EXCLUSIVE,.preTransform=caps.currentTransform,.compositeAlpha=VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR,.presentMode=VK_PRESENT_MODE_FIFO_KHR,.clipped=VK_TRUE};
 VkSwapchainKHR swap;VK(vkCreateSwapchainKHR(device,&sc,0,&swap));uint32_t ni=0;VK(vkGetSwapchainImagesKHR(device,swap,&ni,0));VkImage ims[ni];VK(vkGetSwapchainImagesKHR(device,swap,&ni,ims));
 return resources(p,device,q,family);
}
