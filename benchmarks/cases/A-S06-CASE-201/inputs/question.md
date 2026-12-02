# 原始问题

Does the android dalvik vm use escape analysis optimization?

Any ideas about escape analysis in dalvik? Or when and if it's planned to be added? I consider escape analysis a very important feature in GC languages to avoid churning out objects every time a method is called, and currently I preallocate an object in the class and reset it at the beginning of the method, so I avoid allocation (I am writing 3D games for android...in java), but I find this method ugly and keeps the memory hogged with preallocated objects.
