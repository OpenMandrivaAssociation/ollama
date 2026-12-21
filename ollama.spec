%undefine _debugsource_packages
Name:		ollama
Version:	0.40.25
Release:	1
Summary:	Tool for running AI models on-premise
License:	MIT
Group:		Development/Other
URL:		https://ollama.com
Source0:	https://github.com/ollama/ollama/archive/refs/tags/v%{version}/%{name}-%{version}.tar.gz
# Generated inside the source tree (ABF has no network):
#	go mod vendor
#	tar cJf ../godeps-for-ollama-VERSION.tar.xz vendor
# 0.40.25 does not change go.mod or go.sum, so the 0.40.24 vendor
# tree is reused. go.mod asks for Go 1.26.12.
Source1:	godeps-for-ollama-0.40.24.tar.xz
Source2:	ollama.service
Source3:	%{name}.sysusers
BuildRequires:	golang
BuildRequires:	compiler(go-compiler)
# go-sqlite3 (and optional native GPU probe) need a C compiler
BuildRequires:	pkgconfig(systemd)
BuildRequires:	systemd-rpm-macros
# Inference is the cooker llama.cpp package (PGO, system ggml, Vulkan/ROCm
# via ggml-backend-*). Do not FetchContent the LLAMA_CPP_VERSION pin.
# 0.5.0+ carries Ollama's GGUF translation layer (llama/compat/).
# 0.40.25 pins upstream llama.cpp b13494 (0.40.24 was b13448).
# Packaged llama-cpp 1.1.1 is nightly b12977, behind that pin.
# Linux inference is still llama-server. Do not vendor llama.cpp.
# The flags this release passes still exist there (--no-webui, --offline,
# --kv-unified, --cache-ram, --flash-attn, --load-mode including
# mmap/dio/none, --no-host, --context-shift, --mmproj,
# --no-mmproj-offload, --spec-type, --spec-draft-n-max,
# --spec-draft-backend-sampling, --image-min-tokens, --image-max-tokens,
# --no-log-prefix, --no-log-timestamps) and so do /completion, /health,
# /tts, /tokenize and /apply-template. Do not FetchContent that pin.
# Qwen4 needs llama-server from llama-cpp 1.1.1.
Requires:	llama-cpp-server >= 1.1.1
# llama-quantize is used by `ollama create` (lives in the examples subpackage)
Recommends:	llama-cpp-examples

%description
Ollama is a tool for running AI models on one's own hardware.
It offers a command-line interface and a RESTful API.
New models can be created or existing ones modified in the
Ollama library using the Modelfile syntax.
Source model weights found on Hugging Face and similar sites
can be imported.

Inference is provided by the system llama-cpp package
(llama-server), not a bundled llama.cpp tree.

%prep
%autosetup -n %{name}-%{version} -a1 -p1

# RPM libdir is lib64. Upstream linux discovery looks at ../lib/ollama
# (/usr/lib/ollama when the binary is /usr/bin/ollama). Add the lib64
# candidate in front of that search. Do not replace ml/path.go: 0.40.25
# computes LibOllamaPath from findLibOllamaPath. The linux case still
# starts with ../lib/ollama; this snippet inserts ../lib64/ollama in
# front of it and fails if that pattern is missing.
python - <<'PY'
from pathlib import Path
p = Path("ml/path.go")
text = p.read_text()
old = '\t\tcase "linux":\n\t\t\tadd(filepath.Join(exeDir, "..", "lib", "ollama"))\n'
new = '\t\tcase "linux":\n\t\t\tadd(filepath.Join(exeDir, "..", "lib64", "ollama"))\n\t\t\tadd(filepath.Join(exeDir, "..", "lib", "ollama"))\n'
if old not in text:
    raise SystemExit("linux lib candidate not found in ml/path.go")
p.write_text(text.replace(old, new, 1))
PY

%build
# Offline Go modules from Source1
export GO111MODULE=on
export GOFLAGS="-mod=vendor"
export GOPROXY=off
export GOTOOLCHAIN=local
export CGO_ENABLED=1
export CC=clang
go build -trimpath \
	-ldflags "-s -w -X=github.com/ollama/ollama/version.Version=%{version} -X=github.com/ollama/ollama/server.mode=release" \
	-o ollama .

%install
install -D -m 0755 ollama %{buildroot}%{_bindir}/%{name}
install -D -m 0644 %{SOURCE2} %{buildroot}%{_unitdir}/%{name}.service
install -D -m 0644 %{SOURCE3} %{buildroot}%{_sysusersdir}/%{name}.conf
install -d %{buildroot}%{_localstatedir}/lib/%{name}

mkdir -p %{buildroot}%{_docdir}/%{name}
cp -Ra docs/* %{buildroot}%{_docdir}/%{name}

# Helpers are looked up under LibOllamaPath; use the PGO system binaries.
install -d %{buildroot}%{_libdir}/ollama
ln -s %{_bindir}/llama-server %{buildroot}%{_libdir}/ollama/llama-server
ln -s %{_bindir}/llama-quantize %{buildroot}%{_libdir}/ollama/llama-quantize

%files
%license LICENSE
%doc %{_docdir}/%{name}
%{_bindir}/%{name}
%{_unitdir}/%{name}.service
%{_sysusersdir}/%{name}.conf
%attr(-, ollama, ollama) %{_localstatedir}/lib/%{name}
%{_libdir}/ollama/llama-server
%{_libdir}/ollama/llama-quantize
