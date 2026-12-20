# Elmer steady thermal adapter

`thermal_runtime.run_elmer_thermal(request, opt_in=True,
expected_executable_sha256=reviewed_hash)` accepts the existing
`spike/assembly-tetra-thermal-request/v1` contract. It requires a separately
installed ElmerSolver found by existing `external.elmer` registration/discovery.
No executable, shell command, SIF snippet or mesh-generator command is accepted
in the request. No automatic solver selection or Gmsh dependency is added.

Scope: homogeneous constant scalar conductivity, conforming straight P1 tets,
prescribed temperature and adiabatic exterior boundaries. Mesh admission reuses
the existing thermal validator (including topology/overlap/ownership checks).
Units m/mm are explicitly converted to m. Contacts, sources, anisotropy,
convection, radiation, transient and fluid physics are rejected.

Fixed invocation is `ElmerSolver case.sif` in an owned temporary directory.
The shared process adapter provides cancellation, timeout (1..120 s), 1 GiB
memory limit, bounded streams and a 32 MiB directory budget. Outputs are bounded
to one 16 MiB VTU with matching ordered coordinates/cells and complete
temperatures. The live case requests bulk cells only and double-precision
uncompressed little-endian raw appended arrays. Explicit ASCII remains supported
for compatible inputs. The capped Elmer process uses one OpenMP and BLAS thread.
Input hashes are checked after execution. Temporary files are
cleaned on success and failure. Callers must configure task-owned TEMP/TMP and
check resource reserves before invoking, as with existing native adapters.

The pinned executable hash is identity evidence, not a complete DLL allowlist,
license review, or signed installation. Shared runner environment intentionally
does not forward arbitrary Elmer variables. Runtime dependencies or unsupported
VTU formats fail; no implicit installation or permissive retry is performed.

Normalized temperature, cell Fourier flux, nodal reactions, identities, source
units, input/output hashes and process diagnostics are returned. A completed
process still requires field/residual/conservation admission. `production_qualified`
is always false. Native solver iteration count/version are not invented.
The catalog stays unsupported with no run action until independent native
correlation and the existing qualification gates are satisfied.

