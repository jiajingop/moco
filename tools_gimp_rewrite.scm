; 用 GIMP 把已经拼好的分层 PSD 重新写一遍（GIMP 写出的 PSD 带标准头信息，Cubism 认）
(let* (
       (src "E:\\Comfy-Desktop\\gongJu\\desktop_pet\\live2d\\MOCO\\MOCO_v2_坐姿分层.psd")
       (dst "E:\\Comfy-Desktop\\gongJu\\desktop_pet\\live2d\\MOCO\\MOCO_v3_坐姿分层.psd")
       (img (car (gimp-file-load RUN-NONINTERACTIVE src src)))
       (drawable (car (gimp-image-get-active-drawable img)))
      )
  (gimp-image-set-active-layer img drawable)
  (file-psd-save RUN-NONINTERACTIVE img drawable dst dst 0 0)
  (gimp-image-delete img)
)
(gimp-quit 0)
