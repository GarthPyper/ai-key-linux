# Legal and interoperability notice

This independent project explores running Linux, using the GPU and driving a display on hardware you own or have permission to work on. Ubiquiti and NVIDIA do not sponsor or endorse this project. Product names identify the hardware and software discussed. Their owners retain their trademarks.

## Choose the scope of your experiment

* **Linux and GPU.** The [Linux build](linux/README.md) uses Ubuntu and separately downloaded Jetson components on a spare SSD. It uses the board’s existing EFI boot path. You can run the [CUDA example](gpu/README.md) without changing the panel or copying the factory SSD.
* **Display.** You can [build a splash](display/README.md#build-a-splash) offline using your own artwork. The optional color request communicates with the installed panel software. Installing your own application replaces that software and can permanently change the display. Neither example requires extracting factory firmware.
* **Recovery.** Keep the original SSD intact. It cannot restore the panel. If you lack an authorized, tested way to recover the panel independently, stop at the offline build. Leave protection settings intact.

## Terms to review

[Ubiquiti’s embedded software EULA](https://ui.com/eula/) covers software supplied on the device. Section II(b) restricts copying, modification, distribution, reverse engineering, circumventing software protections and creating substantially similar software. It also requires prior written approval for sharing results of functional or performance evaluations of covered software. The reverse engineering clause recognizes limits imposed by applicable law. Sections II(d) and II(e) address confidential information and trademarks.

The [Terms of Service](https://ui.com/legal/termsofservice/) cover Ubiquiti websites, apps and online services. The [limited warranty](https://ui.com/support/warranty/) excludes unauthorized modifications and damage caused by third-party hardware, software or firmware. Check the terms and statutory rights that apply to your purchase and location.

Under section II(c) of the EULA, external components have their own licenses. Review the [Jetson Linux release materials](https://developer.nvidia.com/embedded/jetson-linux-r363) and the licenses of packages you download before distributing a build. The repository supplies no Ubiquiti firmware, factory disk images or rights to third-party software, artwork or marks.

## Sharing work

When opening an issue or pull request, share your own source, a minimal example and the relevant build error. Remove credentials, private keys, device identifiers and network details. Keep proprietary binaries, firmware dumps, confidential material and unauthorized evaluations of vendor software out of issues, pull requests and releases.

This notice gives general information. It cannot grant permission, change a license or determine whether a legal exception applies. If your rights are unclear, ask the rights holder for written permission or consult qualified counsel before proceeding.
