#!/bin/bash
# still.sh "gpc network" [width] [samples]: build the levels, then path-trace one picture each into out/
export MSYS_NO_PATHCONV=1 UE_SCENES="$1" UE_W=${2:-960} UE_SAMPLES=${3:-64}; HERE=$(cygpath -m "$(cd "$(dirname "$0")" && pwd)"); export UE_DIA=${UE_DIA:-$(cygpath -m ~/films/unreal/dia)}; cd "$UE_DIA"; mkdir -p out
X="$HOME/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"; P=${UE_PROJECT:-$(cygpath -m ~/films/unreal/proj/Romp.uproject)}
"$X" "$P" -ExecutePythonScript="$HERE/still.py" -unattended -nosplash -nop4 -stdout -FullStdOutLogOutput > build.log 2>&1; grep -aE "Python: .*(Error|line)|DIA (done|mesh fog)|LogPython: Error" build.log | sed 's/.*Log[A-Za-z]*: //' | cut -c1-200
for n in $1; do grep -q "DIA done $n" build.log || { echo "build failed $n"; continue; }
 "$X" "$P" /Game/Dia/$n/Stage -game -dpcvars="r.HeterogeneousVolumes=1,r.PathTracing.HeterogeneousVolumes=1" -LevelSequence="/Game/Dia/$n/Seq.Seq" -MoviePipelineConfig="/Game/Dia/$n/Cfg.Cfg" -windowed -resx=640 -resy=360 -unattended -nosplash -nosound -notexturestreaming -stdout -FullStdOutLogOutput > render_$n.log 2>&1; echo "$n exit $? $SECONDS s"; done; ls -la --time-style=+%T out
