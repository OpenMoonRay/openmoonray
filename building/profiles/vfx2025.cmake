# Dependency pins for VFX Reference Platform CY2025.
# The only place versions and checksums live: recipes read everything from here.
# To change a version, edit it here (and its SHA256, if it has one).
# Comments say where a pin differs from the studio's Rez package.
# B031: see building/MAINTAINERS.md#b031 (Rez overrides and upstream spellings).

set(MOONRAY_REFERENCE_PLATFORM "CY2025")

# ---- Platform settings ------------------------------------------------------
# B033: see building/MAINTAINERS.md#b033 (Rocky GCC baseline).
# B008: see building/MAINTAINERS.md#b008 (CUDA/driver compatibility).
# B004: see building/MAINTAINERS.md#b004 (macOS deployment target).
# B006: see building/MAINTAINERS.md#b006 (separate application C++ standard).
set(MOONRAY_MIN_GCC 11)                 # Linux host compiler
set(MOONRAY_CUDA_VERSION 12.8)          # XPU only: CUDA toolkit; 12.8 is the newest the 570 driver runs
set(MOONRAY_OSX_DEPLOYMENT_TARGET 14.0) # macOS: oldest macOS the build runs on
set(MOONRAY_CXX_STANDARD 17)            # dependencies
set(MOONRAY_MOONRAY_CXX_STANDARD 17)    # MoonRay itself must stay at C++17

# ---- Built from git tags (no checksum: the tag is the pin) -------------------
# A recipe uses <NAME>_VERSION to form the upstream tag.
set(BLOSC_VERSION         1.20.1)
set(EMBREE_VERSION        4.2.0)
set(EXPAT_VERSION         2.7.3)        # override: Rez has 2.7.1; superbuild builds its own, newer
set(FMT_VERSION           11.2.0)       # built separately: OIIO's bundled copy failed when tried
set(FREETYPE_VERSION      2.13.3)       # override: Rez has 2.10.4; superbuild builds its own, newer
set(GLFW_VERSION          3.4)
set(IMATH_VERSION         3.1.11)
set(JPEG_VERSION          3.1.2)        # override: Rez has 1.5.3 (libjpeg_turbo); superbuild builds its own, newer
set(JSONCPP_VERSION       1.9.7)
set(LIBPNG_VERSION        1.6.59)       # override: Rez has 1.6.57; superbuild builds its own, newer
set(LIBTIFF_VERSION       4.7.1)        # override: Rez has 4.0.7; built separately because OIIO's bundled copy failed when tried
set(OIDN_VERSION          2.3.3)
set(ONETBB_VERSION        2021.13.0)
set(OPENCOLORIO_VERSION   2.4.2)
set(OPENEXR_VERSION       3.3.14)
set(OPENIMAGEIO_VERSION   3.0.21.0)
set(OPENJPEG_VERSION      2.5.4)
set(OPENSSL_VERSION       3.0.7)
set(OPENSUBDIV_VERSION    3.6.0)        # tag is v<major>_<minor>_<patch>
set(OPENVDB_VERSION       12.1.1)       # Rez adds a studio build digit (12.1.1.0 is upstream 12.1.1)
set(PTEX_VERSION          2.4.3)        # B007: zlib-based release; 2.5 requires libdeflate
set(RANDOM123_VERSION     1.14.0)       # override: Rez has 1.08.3, which has no matching upstream release
set(VULKAN_VERSION        1.4.321)
set(OPENUSD_GIT_TAG       v25.05)       # Rez numbers this 0.<year>.<patch>

# ---- Downloaded as tarballs (version + SHA-256, update together) -------------
set(BOOST_VERSION         1.85.0)
set(BOOST_SHA256          be0d91732d5b0cc6fbb275c7939974457e79b54d6f07ce2e3dfdd68bef883b0b)

set(CPPUNIT_VERSION       1.15.1)
set(CPPUNIT_SHA256        89c5c6665337f56fd2db36bc3805a5619709d51fb136e51937072f63fcc717a7)

set(CURL_VERSION          7.88.1)       # override: Rez has 7.49.1; reconcile
set(CURL_SHA256           cdb38b72e36bc5d33d5b8810f8018ece1baa29a8f215b4495e495ded82bbf3c7)

set(LIBMICROHTTPD_VERSION 0.9.71)
set(LIBMICROHTTPD_SHA256  e8f445e85faf727b89e9f9590daea4473ae00ead38b237cf1eda55172b89b182)

set(LIBUUID_VERSION       1.0.3)        # override: Rez has 1.0.0.0, a studio build number; macOS only, Rocky uses the host package
set(LIBUUID_SHA256        46af3275291091009ad7f1b899de3d0cea0252737550e7919d17237997db5644)

set(LOG4CPLUS_VERSION     2.0.5)        # override: Rez has 1.1.2, which has no matching upstream release
set(LOG4CPLUS_SHA256      6046f0867ce4734f298418c7b7db0d35c27403090bb751d98e6e76aa4935f1af)

set(LUA_VERSION           5.3.5)
set(LUA_SHA256            0c2eed3f960446e1a3e4b9a1ca2f3ff893b6ce41942cf54d5dd59ab4b3b058ac)

set(PYTHON_VERSION        3.11.13)
set(PYTHON_SHA256         0f1a22f4dfd34595a29cf69ee7ea73b9eff8b1cc89d7ab29b3ab0ec04179dad8)

# ISPC is a prebuilt binary, one per OS. MoonRay and OIDN need different versions.
# B001: see building/MAINTAINERS.md#b001.
set(ISPC_VERSION          1.20.0)       # required by MoonRay's generated headers
set(ISPC_SHA256_LINUX     e6412b88aa312fcd10c46f92df0149ccc4d99e53552c4ce127aa6c634fe9b308)
set(ISPC_SHA256_MACOS     2667fa119761d793c63b6c7ee44e104dcccdaccca8212802b340edb8f8e3027d)

set(ISPC_OIDN_VERSION     1.27.0)       # OIDN needs ISPC >= 1.21
set(ISPC_OIDN_SHA256_LINUX e9c3c653ff3241fce8e2f5c2f26fc1d8e80b8dd73a135bc59627221c00f4d30a)
set(ISPC_OIDN_SHA256_MACOS 3803b91a787f5520e7296ad96d7905ce75396dfd1f0f870e1adb039795797b2d)
