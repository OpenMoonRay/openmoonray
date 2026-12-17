# Embree 4.2.0 has ill-formed debug operator<< bodies (they print members that do not
# exist), which recent clang rejects. Fixed upstream in later releases.
# B018: see building/MAINTAINERS.md#b018 (upstream defect).
# B012: see building/MAINTAINERS.md#b012 (retry-safe patch).
# Usage: cmake -DSOURCE_DIR=<embree source> -P embree-4.2.0-debug-operators.cmake
# Safe to run more than once.

function(replace_in_file file from to)
    file(READ ${SOURCE_DIR}/${file} content)
    string(REPLACE "${from}" "${to}" content "${content}")
    file(WRITE ${SOURCE_DIR}/${file} "${content}")
endfunction()

replace_in_file(
    kernels/subdiv/bezier_curve.h
    "\"QuadraticBezierCurve ( (\" << a.u.lower << \", \" << a.u.upper << \"), \""
    "\"QuadraticBezierCurve ( \""
)
replace_in_file(kernels/geometry/pointi.h "\"i {\" << line.v0 << \", \"" "\"i {\"")
