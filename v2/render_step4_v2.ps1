# v2/render_step4_v2.ps1 - Turing Love v2 STEP 4 (A2 + B2) end-to-end delivery gate
#
# ONE slice:  STEP4_V2_MASTER  global f2531..3590  1060 frames  44.166667 s  audio -ss 105.458333
#   -> out\slice_step4_v2.mp4  +  v2\compare_step4_v2_vs_orig.jpg  (26 pairs)
#
# Steps:
#   1) asset pipeline gate       (v2\step4_assets\*.png + heart_seq + manifest, 14 cleaned keyframes)
#   2) rebuild the AEP           (AfterFX -r v2\build_step4_v2.jsx, failures=0 / section + z-order gates)
#   3) aerender.exe              -project <abs .aep> -comp STEP4_V2_MASTER -s 0 -e 1059 -output <abs .mov>
#   4) ffmpeg mux                video from the .mov + audio trimmed out of source\audio.wav at 105.458333
#                                -> out\slice_step4_v2.mp4 (h264 yuv420p + aac 48k stereo)
#   5) delete the temporary .mov (hard gate: it must be gone afterwards)
#   6) ffprobe hard assertions   nb_streams=2 / 1920x1080 / 24-1 / 1060 frames / h264 yuv420p + aac
#   7) python -X utf8 v2\make_compare_step4.py   (26 pairs + every numeric QA gate)
#
# usage: powershell -NoProfile -ExecutionPolicy Bypass -File "F:\...\v2\render_step4_v2.ps1"
#        [-SkipAep] [-SkipAssets] [-SkipRender] [-SkipCompare] [-Test]
param(
    [switch]$SkipAep,
    [switch]$SkipAssets,
    [switch]$SkipRender,
    [switch]$SkipCompare,
    [switch]$Test
)
$ErrorActionPreference = 'Stop'
$v2 = $PSScriptRoot
$root = Split-Path -Parent $v2
$afterfx = (Join-Path $(if ($env:AE_DIR) { $env:AE_DIR } else { "C:\Program Files\Adobe\Adobe After Effects 2022\Support Files" }) "AfterFX.exe")
$ae = (Join-Path $(if ($env:AE_DIR) { $env:AE_DIR } else { "C:\Program Files\Adobe\Adobe After Effects 2022\Support Files" }) "aerender.exe")
$jsx = Join-Path $v2 'build_step4_v2.jsx'
$aep = Join-Path $v2 'step4_v2.aep'
$buildLog = Join-Path $v2 'build_step4_v2_log.txt'
$assetDir = Join-Path $v2 'step4_assets'
$maniPath = Join-Path $v2 'step4_assets_manifest.json'
$outDir = Join-Path $root 'out'
$audio = Join-Path $root 'source\audio.wav'
$py = "python"

$ffmpeg = (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue).Source
if (-not $ffmpeg) {
    $ffmpeg = (if ($env:FFMPEG_PATH) { $env:FFMPEG_PATH } else { "ffmpeg" })
}
$ffprobe = Join-Path (Split-Path $ffmpeg) 'ffprobe.exe'
if (-not (Test-Path $ffmpeg)) { throw "ffmpeg not found ($ffmpeg)" }
if (-not (Test-Path $audio)) { throw "missing audio $audio" }
if (-not (Test-Path $outDir)) { New-Item -ItemType Directory -Path $outDir | Out-Null }
Write-Host "ffmpeg  = $ffmpeg"
Write-Host "ffprobe = $ffprobe"
Write-Host "audio   = $audio"

$s = @{ key = '4'; comp = 'STEP4_V2_MASTER'; start = 0; end = 1059; frames = 1060
        dur = '44.166667'; astart = '105.458333'; mp4 = 'slice_step4_v2.mp4'
        mov = '_tmp_step4_v2.mov'; log = 'aerender_step4_v2_log.txt'; expect = 1060 }

$tmp = Join-Path $outDir $s.mov
$final = Join-Path $outDir $s.mp4

# ------------------------------------------------------------------ 1) asset pipeline gate
if (-not $SkipAssets) {
    if (-not (Test-Path $maniPath)) { throw "missing $maniPath (run v2\build_step4_assets.py)" }
    $mani = Get-Content $maniPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $pngs = (Get-ChildItem $assetDir -Filter '*.png' -ErrorAction SilentlyContinue).Count
    $props = @($mani.plates.PSObject.Properties)
    $missing = @($props | Where-Object { -not (Test-Path (Join-Path $root $_.Value.file)) })
    if ($missing.Count -gt 0) { throw "manifest lists missing plates: $($missing.Count)" }
    $frames = (Get-ChildItem (Join-Path $assetDir 'heart_seq') -Filter 'heart_*.png').Count
    if ($frames -ne 80) { throw "heart sequence has $frames frames (need 80)" }
    $kf = @('assets_norm\DS_A2_HEADHOLD.png', 'assets_norm\DS_A2_DEADPAN.png',
            'assets_norm\CL_A2_EXPLAIN.png', 'assets_norm\DS_S35_STARE.png',
            'assets_norm\DS_B2_GRAPH_STAND.png',
            'assets\special\step4\ds_cry_closed.png',
            'assets\special\step4\ds_cry_lookup.png', 'assets\special\step4\cl_hand_reach.png',
            'assets\special\step4\sp_duo_pull_left.png',
            'assets\special\step4\ds_b2_peek_top.png', 'assets\special\step4\cl_b2_peek_top.png',
            'assets\special\step4\sp_b2_drag_hands_back.png',
            'assets\special\step4\cl_b2_fall_headfirst.png',
            'assets\special\step4\ds_b2_fall_upsidedown.png',
            'assets\special\step4\cl_cry_crouch.png',
            'assets\special\step4\cl_s38_cheer_cu.png',
            'assets\special\step4\ds_s38_wipetear_cu.png')
    foreach ($k in $kf) { if (-not (Test-Path (Join-Path $root $k))) { throw "missing keyframe $k" } }
    Write-Host ("ASSET GATE OK: {0} plate entries = {1} PNGs, heart_seq {2} frames, {3} cleaned keyframes" -f `
        $props.Count, $pngs, $frames, $kf.Count)
}

# ------------------------------------------------------------------ 2) rebuild the AEP
if (-not $SkipAep) {
    Get-Process AfterFX, aerender -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep -Seconds 2
    if (Test-Path $buildLog) { Remove-Item $buildLog -Force }
    if (Test-Path $aep) { Remove-Item $aep -Force }
    $sw0 = [Diagnostics.Stopwatch]::StartNew()
    $p = Start-Process -FilePath $afterfx -ArgumentList @('-r', $jsx) -PassThru
    try { $p | Wait-Process -Timeout 2400 } catch { Write-Host "AfterFX still running after 2400s" }
    for ($i = 0; $i -lt 150; $i++) {
        if ((Test-Path $aep) -and ((Get-Item $aep).Length -gt 200KB)) { break }
        Start-Sleep -Seconds 2
    }
    $sw0.Stop()
    Get-Process AfterFX -ErrorAction SilentlyContinue | Stop-Process -Force
    if (-not (Test-Path $aep)) { throw "AfterFX did not save $aep (see $buildLog)" }
    Write-Host ("AEP built in {0:N1}s -> {1} ({2:N0} bytes)" -f $sw0.Elapsed.TotalSeconds, $aep, (Get-Item $aep).Length)
}
if (-not (Test-Path $buildLog)) { throw "missing build log $buildLog" }
Get-Content $buildLog -Encoding UTF8 | Select-Object -Last 12
$logTxt = Get-Content $buildLog -Raw -Encoding UTF8
if ($logTxt -match 'FATAL') { throw "builder raised FATAL - see $buildLog" }
if ($logTxt -notmatch 'BUILD_RESULT[^\r\n]*failures=0') {
    $res = [regex]::Match($logTxt, 'BUILD_RESULT[^\r\n]*')
    throw "build gate failed: expected failures=0, got '$($res.Value)'"
}
if ($logTxt -notmatch 'SECTION GATE OK') { throw "section gate missing - see $buildLog" }
if ($logTxt -notmatch 'ZORDER GATE OK') { throw "z-order gate missing - see $buildLog" }
if ($logTxt -notmatch 'HEART SEQ GATE OK') { throw "heart sequence gate missing - see $buildLog" }
$br = [regex]::Match($logTxt, 'BUILD_RESULT[^\r\n]*').Value
Write-Host "BUILD GATE OK: $br"

# ------------------------------------------------------------------ 3) aerender -> temp mov
if (-not $SkipRender) {
    if (Test-Path $tmp) { Remove-Item $tmp -Force }
    $sw = [Diagnostics.Stopwatch]::StartNew()
    # native stderr must never become a terminating PowerShell error: redirect both streams
    # to files instead of piping aerender through Tee-Object.
    $aeOut = Join-Path $outDir $s.log
    $aeErr = Join-Path $outDir ($s.log -replace '\.txt$', '_stderr.txt')
    $prevEA = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $pa = Start-Process -FilePath $ae -PassThru -NoNewWindow -Wait `
        -ArgumentList @('-project', $aep, '-comp', $s.comp, '-s', "$($s.start)", '-e', "$($s.end)", '-output', $tmp) `
        -RedirectStandardOutput $aeOut -RedirectStandardError $aeErr
    $aeCode = $pa.ExitCode
    $ErrorActionPreference = $prevEA
    $sw.Stop()
    Write-Host ("aerender exit={0} elapsed={1:N1}s" -f $aeCode, $sw.Elapsed.TotalSeconds)
    Get-Content $aeOut -Encoding UTF8 -ErrorAction SilentlyContinue | Select-Object -Last 4
    if (-not (Test-Path $tmp)) { throw "render produced nothing at $tmp" }
    Write-Host ("render bytes = {0:N0}" -f (Get-Item $tmp).Length)
}

$verifyOnly = $false
if (-not (Test-Path $tmp)) {
    if ($SkipRender -and (Test-Path $final)) {
        $verifyOnly = $true
        Write-Host "verify-only run: re-asserting the existing $($s.mp4)"
    } else {
        throw "no rendered mov at $tmp"
    }
}

# ------------------------------------------------------------------ 4) mux + 5) drop the temp mov
if (-not $verifyOnly) {
    $aff = @('-y', '-v', 'error', '-i', $tmp,
             '-ss', $s.astart, '-t', $s.dur, '-i', $audio,
             '-map', '0:v:0', '-map', '1:a:0', '-dn', '-map_metadata', '-1',
             '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-r', '24',
             '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2',
             '-frames:v', "$($s.frames)", '-movflags', '+faststart', '-shortest', $final)
    & $ffmpeg @aff
    if ($LASTEXITCODE -ne 0) { throw "ffmpeg mux failed for $($s.mp4)" }
    Remove-Item $tmp -Force
    if (Test-Path $tmp) { throw "temporary mov still present at $tmp" }
    Write-Host "muxed -> $final ; temporary .mov deleted ($tmp gone)"
}

# ------------------------------------------------------------------ 6) hard assertions
$vjson = & $ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames,width,height,r_frame_rate,codec_name,pix_fmt,nb_frames,avg_frame_rate -of json $final
$ajson = & $ffprobe -v error -select_streams a:0 -show_entries stream=codec_name,sample_rate,channels,bit_rate,duration -of json $final
$sjson = & $ffprobe -v error -show_entries stream=index,codec_type,codec_name -of json $final
$fjson = & $ffprobe -v error -show_entries format=nb_streams,duration,size,format_name -of json $final
Write-Host "VIDEO: $vjson"
Write-Host "AUDIO: $ajson"
Write-Host "FORMAT: $fjson"

$v = ($vjson | ConvertFrom-Json).streams[0]
$aud = ($ajson | ConvertFrom-Json).streams[0]
$st = ($sjson | ConvertFrom-Json).streams
$fm = ($fjson | ConvertFrom-Json).format
$types = @($st | ForEach-Object { $_.codec_type })
if ([int]$fm.nb_streams -ne 2) { throw "nb_streams != 2 ($($fm.nb_streams))" }
if ($types.Count -ne 2 -or $types[0] -ne 'video' -or $types[1] -ne 'audio') { throw "stream order/typing wrong: $($types -join ',')" }
if ([int]$v.nb_read_frames -ne $s.expect) { throw "nb_read_frames != $($s.expect) ($($v.nb_read_frames))" }
if ([int]$v.width -ne 1920 -or [int]$v.height -ne 1080) { throw "resolution != 1920x1080" }
if ($v.r_frame_rate -ne '24/1') { throw "fps != 24/1 ($($v.r_frame_rate))" }
if ($v.codec_name -ne 'h264') { throw "video codec != h264 ($($v.codec_name))" }
if ($v.pix_fmt -ne 'yuv420p') { throw "pix_fmt != yuv420p ($($v.pix_fmt))" }
if ($aud.codec_name -ne 'aac') { throw "audio codec != aac ($($aud.codec_name))" }
if ([int]$aud.sample_rate -ne 48000) { throw "audio sample rate != 48000 ($($aud.sample_rate))" }
if ([int]$aud.channels -ne 2) { throw "audio channels != 2 ($($aud.channels))" }
$ddur = [double]$fm.duration
if ([math]::Abs($ddur - [double]$s.dur) -gt 0.06) { throw "duration != $($s.dur) ($ddur)" }
if (-not (Test-Path $tmp)) { Write-Host "TEMP MOV GATE OK: $tmp absent" } else { throw "temp mov still on disk" }
Write-Host ("ASSERTIONS PASSED: 2 streams (h264 yuv420p + aac) / {0} frames / {1}x{2} / {3} / {4:N6}s / {5:N1} MB" -f `
    $v.nb_read_frames, $v.width, $v.height, $v.r_frame_rate, $ddur, ((Get-Item $final).Length / 1MB))

# ------------------------------------------------------------------ 7) comparison sheet + numeric gates
if (-not $SkipCompare) {
    & $py -X utf8 (Join-Path $v2 'make_compare_step4.py')
    if ($LASTEXITCODE -ne 0) { throw "compare sheet failed for step 4" }
}

Write-Host ""
Write-Host "VERIFY OK -> slice_step4_v2.mp4 ($((Get-Item $final).Length/1MB) MB)"
Write-Host "SHEET -> v2\compare_step4_v2_vs_orig.jpg"
exit 0
