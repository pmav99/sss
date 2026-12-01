# Pixi sources this script when it activates an environment.
#
# PEP 668: an EXTERNALLY-MANAGED file in the standard-library directory makes
# pip and uv refuse to install into the environment. Pixi installs its own
# PyPI dependencies without them, so `pixi install` still works.
for stdlib in "$CONDA_PREFIX"/lib/python3.*/; do
    marker="${stdlib}EXTERNALLY-MANAGED"
    if [ -f "${stdlib}os.py" ] && [ ! -f "$marker" ]; then
        # A read-only environment keeps working without the marker.
        printf '%s\n' '[externally-managed]' \
            'Error=Pixi manages this environment. Add packages to pixi.toml.' \
            2>/dev/null >"$marker" || :
    fi
done
unset stdlib marker
