#include <cuda.h>
#include <unistd.h>
#include <stdlib.h>
#define CC(call) do{CUresult e=(call);if(e){const char* reason;cuGetErrorName(e,&reason);fprintf(stderr,"CUDA %s: %s\n",#call,reason);exit(33);}}while(0)
static VkDevice logical;
static VkSemaphore sems[2];
static PFN_vkGetSemaphoreFdKHR semfd;
int external_semfd(int i){
 VkSemaphoreGetFdInfoKHR g={.sType=VK_STRUCTURE_TYPE_SEMAPHORE_GET_FD_INFO_KHR,.semaphore=sems[i],.handleType=VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_OPAQUE_FD_BIT};int fd=-1;
 if(semfd(logical,&g,&fd)!=VK_SUCCESS)abort();return fd;
}
int imagefds[3];CUsurfObject surfaces[3];CUtexObject textures[3];CUexternalSemaphore external_sems[2];
static int resources(VkPhysicalDevice pd,VkDevice dev,VkQueue q,unsigned family){
 logical=dev;VkPhysicalDeviceMemoryProperties props;vkGetPhysicalDeviceMemoryProperties(pd,&props);
 PFN_vkGetMemoryFdKHR getfd=(void*)vkGetDeviceProcAddr(dev,"vkGetMemoryFdKHR");semfd=(void*)vkGetDeviceProcAddr(dev,"vkGetSemaphoreFdKHR");if(!getfd||!semfd)return 6;
 VkCommandPool pool;VkCommandPoolCreateInfo pc={.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,.queueFamilyIndex=family};VK(vkCreateCommandPool(dev,&pc,0,&pool));
 VkCommandBuffer cmd;VkCommandBufferAllocateInfo ca={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=pool,.commandBufferCount=1};VK(vkAllocateCommandBuffers(dev,&ca,&cmd));
 VkCommandBufferBeginInfo start={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};VK(vkBeginCommandBuffer(cmd,&start));
 for(int i=0;i<3;i++){
  VkExternalMemoryImageCreateInfo ext={.sType=VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_IMAGE_CREATE_INFO,.handleTypes=VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_FD_BIT};
  VkImageCreateInfo ci={.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,.pNext=&ext,.imageType=VK_IMAGE_TYPE_2D,.format=VK_FORMAT_R16G16B16A16_SFLOAT,.extent={2560,1440,1},.mipLevels=1,.arrayLayers=1,.samples=VK_SAMPLE_COUNT_1_BIT,.tiling=VK_IMAGE_TILING_OPTIMAL,.usage=VK_IMAGE_USAGE_TRANSFER_DST_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_STORAGE_BIT};
  VkImage image;VK(vkCreateImage(dev,&ci,0,&image));VkMemoryRequirements req;vkGetImageMemoryRequirements(dev,image,&req);
  unsigned mi=0;for(;mi<props.memoryTypeCount;mi++)if((req.memoryTypeBits&(1u<<mi))&&(props.memoryTypes[mi].propertyFlags&VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT))break;if(mi==props.memoryTypeCount)return 6;
  VkMemoryDedicatedAllocateInfo ded={.sType=VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO,.image=image};
  VkExportMemoryAllocateInfo ex={.sType=VK_STRUCTURE_TYPE_EXPORT_MEMORY_ALLOCATE_INFO,.pNext=&ded,.handleTypes=VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_FD_BIT};
  VkMemoryAllocateInfo ma={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.pNext=&ex,.allocationSize=req.size,.memoryTypeIndex=mi};VkDeviceMemory mem;VK(vkAllocateMemory(dev,&ma,0,&mem));VK(vkBindImageMemory(dev,image,mem,0));
  VkMemoryGetFdInfoKHR fi={.sType=VK_STRUCTURE_TYPE_MEMORY_GET_FD_INFO_KHR,.memory=mem,.handleType=VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_FD_BIT};VK(getfd(dev,&fi,&imagefds[i]));int fd;VK(getfd(dev,&fi,&fd));
  CUDA_EXTERNAL_MEMORY_HANDLE_DESC ed={.type=CU_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_FD,.handle.fd=fd,.size=req.size,.flags=CUDA_EXTERNAL_MEMORY_DEDICATED};CUexternalMemory em;CC(cuImportExternalMemory(&em,&ed));
  CUDA_EXTERNAL_MEMORY_MIPMAPPED_ARRAY_DESC ad={.arrayDesc={.Width=2560,.Height=1440,.Format=CU_AD_FORMAT_HALF,.NumChannels=4,.Flags=CUDA_ARRAY3D_SURFACE_LDST},.numLevels=1};
  CUmipmappedArray mm;CUarray ar;CC(cuExternalMemoryGetMappedMipmappedArray(&mm,em,&ad));CC(cuMipmappedArrayGetLevel(&ar,mm,0));
  CUDA_RESOURCE_DESC rd={.resType=CU_RESOURCE_TYPE_ARRAY,.res.array.hArray=ar};CC(cuSurfObjectCreate(&surfaces[i],&rd));
  CUDA_TEXTURE_DESC td={.addressMode={CU_TR_ADDRESS_MODE_CLAMP,CU_TR_ADDRESS_MODE_CLAMP,CU_TR_ADDRESS_MODE_CLAMP},.filterMode=CU_TR_FILTER_MODE_LINEAR,.flags=CU_TRSF_NORMALIZED_COORDINATES};CC(cuTexObjectCreate(&textures[i],&rd,&td,0));
  VkImageMemoryBarrier b={.sType=VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER,.oldLayout=VK_IMAGE_LAYOUT_UNDEFINED,.newLayout=VK_IMAGE_LAYOUT_GENERAL,.srcQueueFamilyIndex=family,.dstQueueFamilyIndex=VK_QUEUE_FAMILY_EXTERNAL,.image=image,.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1}};
  vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,0,0,0,0,0,1,&b);
 }
 VK(vkEndCommandBuffer(cmd));VkSubmitInfo sub={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.commandBufferCount=1,.pCommandBuffers=&cmd};VK(vkQueueSubmit(q,1,&sub,VK_NULL_HANDLE));VK(vkQueueWaitIdle(q));
 for(int i=0;i<2;i++){
  VkExportSemaphoreCreateInfo sc={.sType=VK_STRUCTURE_TYPE_EXPORT_SEMAPHORE_CREATE_INFO,.handleTypes=VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_OPAQUE_FD_BIT};
  VkSemaphoreCreateInfo c={.sType=VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO,.pNext=&sc};VK(vkCreateSemaphore(dev,&c,0,&sems[i]));
  CUDA_EXTERNAL_SEMAPHORE_HANDLE_DESC desc={.type=CU_EXTERNAL_SEMAPHORE_HANDLE_TYPE_OPAQUE_FD,.handle.fd=external_semfd(i)};CC(cuImportExternalSemaphore(&external_sems[i],&desc));
 }
 return 0;
}
