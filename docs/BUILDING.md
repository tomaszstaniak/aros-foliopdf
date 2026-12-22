# Building Folio

## Requirements

- An AROS cross toolchain for the target (`x86_64-aros-gcc`, `-g++`, `-ar`,
  `-strip`; for the Raspberry Pi the AROS Clang wrapper) and a matching SDK (`Developer/` with `include/` and `lib/`). The toolchain,
  SDK and target system must use the same ABI. ABIv11 and mainline ABIv1
  binaries are not interchangeable.
- GNU make 4 (macOS's `/usr/bin/make` is 3.81; use `gmake`), bash, python3,
  git, zip.

Create the local configuration:

```sh
cp local.env.example local.env
```

Set `AROS_GCC_ROOT` to the directory containing the cross tools and
`AROS_SDK` to the matching SDK in `local.env`. `scripts/env.sh` reads it; environment variables override it.
`AROS_TARGET` selects `one` (x86_64 ABIv11, the default), `mainline`
(x86_64 ABIv1) or `raspi` (aarch64 ABIv1, Raspberry Pi); outputs go to
`build/<target>/`. A `local.<target>.env` beside `local.env` holds that
target's `AROS_GCC_ROOT`, `AROS_SDK` and `AROS_BUILD_VOLUME`; its values
win over `local.env`, the environment wins over both. For `mainline` and
`raspi` the SDK is passed to the compiler as `--sysroot` (`AROS_SYSROOT`,
default `AROS_SDK`); for `one` the compiler's built-in SDK is used unless
`AROS_SYSROOT` is set. The `raspi` tools are `aarch64-aros-clang`,
`-clang++`, `-ar`, `-strip` (the AROS Clang wrapper); the x86_64 ones GCC.
Objects, libraries and binaries of the three targets never share a
directory.

The GLA probe (`tests/guest/glaprobe.c`, an experiment, not part of Folio)
is built by hand: `$AROS_CC --sysroot=… -O2 -Wall -o build/<target>/probe/glaprobe tests/guest/glaprobe.c -lGL -lm`.

## Steps

```
scripts/bootstrap.sh
```

Clones MuPDF at the revision in `upstreams.json` (with its `thirdparty/`
submodules) into `upstream/mupdf`, and creates `work/mupdf` with the patch
series from `patches/mupdf/series` applied. `upstream/` is never edited.
Running it again verifies that `work/` still matches pin + series by content.

```
scripts/build-mupdf.sh
```

Runs MuPDF's own GNU make build in `work/mupdf` with `OS=AROS` and the cross
tools, producing `build/<target>/mupdf/libmupdf.a`, `libmupdf-third.a` and
`mutool`. The build configuration is:

- `USE_SYSTEM_LIBS=no`: bundled FreeType, libjpeg, lcms2, zlib, jbig2dec
  and OpenJPEG are linked statically.
- `html=no xps=no svg=no extract=no brotli=no mujs=no`, no Tesseract, barcode,
  curl or libcrypto. PDF reading and annotation do not need them; each can be
  re-enabled only after checking their build and runtime dependencies.
- No viewer (`platform/gl`, `platform/x11`): Folio is the viewer.

```
scripts/build-folio.sh
```

Compiles `src/folio.c` against the headers in `work/mupdf/include` and links
`-lmupdf -lmupdf-third -lpthread -lm` (the render worker's lock and
condition variable are pthread ones; lcms2 also uses pthread mutexes). Output:
`build/<target>/Folio`, not stripped.

## Tests

Run the host tests with a system C compiler:

```sh
sh scripts/test-queue.sh
sh scripts/test-layout.sh
sh scripts/test-pageinput.sh
sh scripts/test-worker.sh
sh scripts/test-renderpolicy.sh
sh scripts/test-prefs.sh
```

These cover render request states, the render worker's protocol (with fake
renders: stale results, aborts, document changes, failures, the single job
slot and stopping; also under ThreadSanitizer when the compiler supports
it), page/spread geometry and page-number validation. They do not exercise
Zune, MuPDF, AROS threads or clipboard receivers.

`tests/fixtures/make-heavy-pdf.py` writes `heavy.pdf`, eight pages that are
slow to rasterise (vectors, a large image, transparency, a light control
page), for render timing. It is generated, not stored.
Test the target executable on the matching AROS system before publishing.

## Packaging

```sh
APKG_PACK=/path/to/apkg-pack.pyz LHA_WRITER=/path/to/lha scripts/make-release.sh
```

Packs the executables already built for `one`, `mainline` and `raspi`
(or the targets named as arguments) into `dist/<ver>/`:
`Folio-<ver>.x86_64-aros-v11.zip`, `Folio-<ver>.x86_64-aros-v1.zip` and
`Folio-<ver>.aarch64-aros-raspi.zip`, arospkg packages made and checked by
apkg-pack, each with the icon, README, licence texts, SHA256SUMS and the
target's description from `packaging/catalogue/` as
`.arospkg/manifest.toml`; the same files as `.lha` when `LHA_WRITER` (a
create-capable classic lha) is set; `Folio-<ver>-source.zip` (this
repository; MuPDF is pinned by commit and reconstructed by
`scripts/bootstrap.sh`); and `SHA256SUMS-<ver>`. The x86_64 executables
are stripped with `--strip-unneeded --remove-section .comment`, the
Raspberry Pi one is not.

The version is the one in the `$VER` string of `src/folio.c`; every
manifest and the changelog must name it. The source ZIP comes from
`git archive HEAD`, so the script refuses uncommitted tracked changes and
executables whose build log does not name a clean HEAD. It stages archives
but does not publish them.

## Porting constraints

- **Never fully strip an AROS x86_64 executable.** `x86_64-aros-strip` with no
  options produces a file that loads without its `.text` relocations applied
  and dies in the first `OpenLibrary()`. `--strip-unneeded` is safe. Patch
  0001 removes `-Wl,-s` from MuPDF's release link for the same reason.
- **`--gc-sections` is rejected** by the AROS linker for executables
  (relocatable objects). Patch 0001 removes it.
- **PDF dates.** Patch 0002 supplies a local `timegm()` replacement
  for `pdf_parse_date()`. The patch header records its validation.
- **Stack.** The program sets `__stack` to 8 MB, but the ABIv11 runtime
  does not swap to it, so a Shell start needs `Stack 8388608`. A
  Workbench start uses the icon's stack size; the icon made by
  `scripts/mkicon.py` carries 8 MB. With the default 40 KB, FreeType
  overflows the stack on the first page.
- **Fonts.** The URW base35 fonts are compiled into the binary from MuPDF's
  `resources/`; the build regenerates their `generated/*.c` sources with a
  bash script, so no host-compiled helper is needed.
- The build rewrites 16 tracked files under `work/mupdf/generated/` with
  byte-equivalent content, which leaves `work/` dirty. `git -C work/mupdf
  checkout -- generated` restores them; do not commit them into a patch.

## Patch workflow

`upstream/mupdf` is a clean checkout, `work/mupdf` the editable copy. Edit
in `work/`, stage with `git -C work/mupdf add`, then

```
scripts/save-patch.sh 0003-short-name --problem "..." --solution "..." --scope "..."
```

writes `patches/mupdf/0003-short-name.patch` with a header (problem,
solution, scope, base commit, upstream status) and appends it to `series`.
`scripts/check-reproduction.sh` applies the whole series to the pinned base
in a temporary directory. Changes inside `thirdparty/` submodules are not
covered by the in-sync check; keep them out of the series or handle the
submodule separately.

## Icon

```
scripts/mkicon.py assets/icon/Folio.png assets/icon/Folio-selected.png packaging/Folio.info --stack 8388608
scripts/mkicon.py assets/icon/drawer.png assets/icon/drawer-selected.png packaging/drawer.info --drawer 80,80,460,200
```

An AROS PNG icon is a PNG with an `icOn` chunk (type, stack size, drawer window) followed by a second PNG for the selected state. The pictures and their licences are described in [assets/icon](../assets/icon/README.md).

## Optional GPU document renderer

When the selected SDK supplies libGL.a, the build includes the pinned MIT
GLSurface sources in third_party/zunekit. FOLIO_GPU=cpu disables that build
path. AUTO checks the actual GL renderer, rejects software and unrecognized
renderers, and requires textures of at least 1024 pixels and NPOT support.
Launcher screen-composition checks are not evidence of hardware OpenGL.

--cpu forces the existing document renderer. --gl-test is diagnostic only:
it permits software OpenGL to exercise rendering correctness. With -l,
the backend and GL identity are logged. The renderer caches RGB page bands
(up to 128 entries and 64 MiB accounted as four bytes per texel), scales and
positions them on GPU, and draws search/link/selection overlays in GL.
MuPDF rasterization remains on the existing worker. Texture identities
are invalidated before the corresponding CPU image is freed; hiding the
view discards the whole GPU cache. An upload/frame failure repaints on CPU.
Hardware speed remains unmeasured; build success
is not evidence of GPU acceleration. The Raspberry Pi SDK used here supplies no libGL.a, so its package uses CPU.

For failure-path checks, `--gl-test --gpu-fail-upload 1` refuses the first
texture upload; `--gl-test --gpu-fail-frame 3` refuses the third frame. Both
must show a complete CPU frame and leave navigation and document data usable.
These switches are diagnostics, not persistent preferences. A known software
renderer is probed once per screen/bitmap in AUTO, including across relayout.
