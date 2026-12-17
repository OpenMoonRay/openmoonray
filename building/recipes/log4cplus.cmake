# 2.0.5 already caps its thread pool at 4; the old MoonRay patch no longer applies.

string(REPLACE "." "_" _log4cplus_tag ${LOG4CPLUS_VERSION})

moonray_make_dep(
    log4cplus
    URL https://github.com/log4cplus/log4cplus/releases/download/REL_${_log4cplus_tag}/log4cplus-${LOG4CPLUS_VERSION}.tar.xz
    SHA256 ${LOG4CPLUS_SHA256}
    ARTIFACTS lib/liblog4cplus*
)
