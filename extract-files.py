#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: 2024 The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

from extract_utils.fixups_blob import (
    blob_fixup,
    blob_fixups_user_type,
)
from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)

namespace_imports = [
    'device/xiaomi/sm8550-common',
    'hardware/qcom-caf/sm8550',
    'hardware/xiaomi',
]

# The Dolby HEVC blobs build a GraphicBuffer-sized object with operator new
# right after UnwrapNativeCodec2GrallocHandle, and reserve 0x100 bytes for it:
#
#     mov  x20, x0            <- unwrapped handle
#     mov  w0, #0x100         <- size passed to operator new
#     bl   _Znwm
#
# Current libui writes that object through offset 0xd28, so 256 bytes overrun the
# heap. That is what crashes MIUI Camera when Dolby Vision recording is enabled:
# the corruption happens while Dolby metadata is generated and while EGL runs.
# Reserving 0x1000 instead fixes it.
#
# The pattern is the mov plus the following operator new call so it stays unique.
# c2.dolby.hevc.enc.so also contains an unrelated "mov w0, #0x100" at 0x1d4c8
# that belongs to C2AndroidMemoryUsage::FromGrallocUsage; a bare 4-byte pattern
# would corrupt it, so do not shorten this.
GRAPHICBUFFER_ALLOC_ENCODER = (b'\x00\x20\x80\x52\x03\x42\x00\x94',
                               b'\x00\x00\x82\x52\x03\x42\x00\x94')
GRAPHICBUFFER_ALLOC_DECODER = (b'\x00\x20\x80\x52\x74\x54\x00\x94',
                               b'\x00\x00\x82\x52\x74\x54\x00\x94')

blob_fixups: blob_fixups_user_type = {
    'vendor/lib64/c2.dolby.client.so' : blob_fixup()
        .add_needed('libcodec2_hidl_shim.so'),
    'vendor/lib64/c2.dolby.hevc.enc.so' : blob_fixup()
        .binary_regex_replace(*GRAPHICBUFFER_ALLOC_ENCODER)
        .add_needed('libstagefright_foundation-v33.so'),
    'vendor/lib64/c2.dolby.hevc.dec.so' : blob_fixup()
        .binary_regex_replace(*GRAPHICBUFFER_ALLOC_DECODER)
        .add_needed('libstagefright_foundation-v33.so'),
    'vendor/lib64/c2.dolby.hevc.sec.dec.so' : blob_fixup()
        .binary_regex_replace(*GRAPHICBUFFER_ALLOC_DECODER)
        .add_needed('libstagefright_foundation-v33.so'),
    (
        'vendor/lib64/libDecoderProcessor.so',
        'vendor/lib64/libdlbdsservice.so',
        'vendor/lib64/libdlbpreg.so',
        'vendor/lib64/libswspatializer_ext.so',
        'vendor/lib64/soundfx/libdlbvol.so',
        'vendor/lib64/soundfx/libhwdap.so',
        'vendor/lib64/soundfx/libswspatializer.so',
    ): blob_fixup()
        .add_needed('libstagefright_foundation-v33.so'),
    (
        'vendor/etc/media_codecs_kalama_vendor.xml',
        'vendor/etc/media_codecs_kalama_vendor_without_dvenc.xml',
    ): blob_fixup()
        .regex_replace(r'(?m)^.*<Include href="media_codecs_(google_audio|google_c2|google_telephony|mi_c2_audio|vendor_audio)\.xml".*\n', ''),
    (
        'vendor/bin/hw/dolbycodec2',
        'vendor/bin/hw/vendor.dolby.media.c2@1.0-service',
    ): blob_fixup()
        # Android 17's ComponentStore is 0x120 bytes, but these services
        # still allocate the Android 16 size (0x108) and overflow RefBase.
        # Raise the movz immediate to 0x120.
        .binary_regex_replace(b'\x00\x21\x80\x52', b'\x00\x24\x80\x52'),
}  # fmt: skip

module = ExtractUtilsModule(
    'sm8550-common-dolby',
    'xiaomi',
    blob_fixups=blob_fixups,
    namespace_imports=namespace_imports,
)

if __name__ == '__main__':
    utils = ExtractUtils.device(module)
    utils.run()