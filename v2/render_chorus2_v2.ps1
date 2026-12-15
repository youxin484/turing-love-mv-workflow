# v2/render_chorus2_v2.ps1 - Turing Love v2 Chorus 2 end-to-end delivery gate
#
#   1) AfterFX.exe -r v2\build_chorus2_v2.jsx   -> v2\chorus2_v2.aep  (BUILD_RESULT failures=0)
#   2) aerender.exe -project <abs .aep> -comp CHORUS2_V2_MASTER -s 0 -e 644 -output <abs .mov>
#   3) ffmpeg: video from the .mov + audio trimmed out of source\audio.wav at exactly
#      149.625 s for 26.875 s -> out\slice_chorus2_v2.mp4 (h264 yuv420p + aac 48k stereo)
#   4) delete the temporary .mov (hard gate: it must be gone afterwards)
#   5) ffprobe hard assertions: nb_streams=2 / 1920x1080 / 24-1 / 645 frames / h264 + aac
#   6) v2\make_compare_chorus2.py -> v2\compare_chorus2_v2_vs_orig.jpg (24 pairs)
#
# usage: powershell -ExecutionPolicy Bypass -File v2\render_chorus2_v2.ps1
#        [-Start 0] [-End 644] [-SkipAep] [-SkipRender] [-SkipCompare] [-Test]
param(
    [int]$Start = 0,
    [int]$End = 644,
    [switch]$SkipAep,
    [switch]$SkipRender,
    [switch]$SkipCompare,
    [switch]$Test
)
$ErrorActionPreference = 'Stop'
$v2 = $PSScriptRoot
$root = Split-Path -Parent $v2
$afterfx = (Join-Path $(if ($env:AE_DIR) { $env:AE_DIR } else { "C:\Program Files\Adobe\Adobe After Effects 2022\Support Files" }) "AfterFX.exe")
$ae = (Join-Path $(if ($env:AE_DIR) { $env:AE_DIR } else { "C:\Program Files\Adobe\Adobe After Effects 2022\Support Files" }) "aerender.exe")
$jsx = Join-Path $v2 'build_chorus2_v2.jsx'
$aep = Join-Path $v2 'chorus2_v2.aep'
$buildLog = Join-Path $v2 'build_chorus2_v2_log.txt'
$outDir = Join-Path $root 'out'
$audio = Join-Path $root 'source\audio.wav'
$frames = $End - $Start + 1
$full = ($Start -eq 0 -and $End -eq 644)
$tmp = if ($full -and -not $Test) { Join-Path $outDir '_tmp_chorus2_v2.mov' } else { Join-Path $outDir '_tmp_chorus2_v2_test.mov' }
$finalName = if ($full -and -not $Test) { 'slice_chorus2_v2.mp4' } else { '_test_slice_chorus2_v2.mp4' }
$final = Join-Path $outDir $finalName

$ffmpeg = (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue).Source
if (-not $ffmpeg) {
    $ffmpeg = (if ($env:FFMPEG_PATH) { $env:FFMPEG_PATH } else { "ffmpeg" })
}
$ffprobe = Join-Path (Split-Path $ffmpeg) 'ffprobe.exe'
if (-not (Test-Path $ffmpeg)) { throw "ffmpeg not found ($ffmpeg)" }
Write-Host "ffmpeg  = $ffmpeg"
Write-Host "ffprobe = $ffprobe"
Write-Host "range   = f$Start..f$End ($frames frames) -> $finalName"

# ------------------------------------------------------------------ 1) rebuild the AEP
if (-not $SkipAep) {
    Get-Process AfterFX, aerender -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep -Seconds 2
    if (Test-Path $buildLog) { Remove-Item $buildLog -Force }
    if (Test-Path $aep) { Remove-Item $aep -Force }
    $sw0 = [Diagnostics.Stopwatch]::StartNew()
    $p = Start-Process -FilePath $afterfx -ArgumentList @('-r', $jsx) -PassThru
    try { $p | Wait-Process -Timeout 2400 } catch { Write-Host "AfterFX still running after 2400s" }
    for ($i = 0; $i -lt 120; $i++) {
        if ((Test-Path $aep) -and ((Get-Item $aep).Length -gt 200KB)) { break }
        Start-Sleep -Seconds 2
    }
    $sw0.Stop()
    Get-Process AfterFX -ErrorAction SilentlyContinue | Stop-Process -Force
    if (-not (Test-Path $aep)) { throw "AfterFX did not save $aep (see $buildLog)" }
    Write-Host ("AEP built in {0:N1}s -> {1} ({2:N0} bytes)" -f $sw0.Elapsed.TotalSeconds, $aep, (Get-Item $aep).Length)
    if (-not (Test-Path $buildLog)) { throw "missing build log $buildLog" }
    Get-Content $buildLog | Select-Object -Last 12
    $logTxt = Get-Content $buildLog -Raw
    if ($logTxt -match 'FATAL') { throw "builder raised FATAL - see $buildLog" }
    if ($logTxt -notmatch 'BUILD_RESULT .*failures=0 ') {
        $res = [regex]::Match($logTxt, 'BUILD_RESULT[^\r\n]*')
        throw "build gate failed: expected failures=0, got '$($res.Value)'"
    }
    # v2.8 HARD GATE: every character layer must be planted (0 deg / 0 hop / 0 lean /
    # constant scale / motion blur off) and the spec must carry no wobble instruction.
    if ($logTxt -notmatch 'ZERO-WOBBLE GATE OK: all \d+ character layers are PLANTED') {
        throw "zero-wobble gate missing/failed - see $buildLog"
    }
    if ($logTxt -notmatch 'SPEC WOBBLE GATE OK') {
        throw "spec wobble gate missing/failed - see $buildLog"
    }
    if ($logTxt -match 'ZERO-WOBBLE GATE FAIL') {
        throw "zero-wobble gate FAILED - see $buildLog"
    }
    # v2.10 HARD GATE: translation may only come from the 4 measured original-MV families,
    # through explicit pos_kfs curves; every hold key must be exactly (dx=0, dy=0).
    if ($logTxt -notmatch 'SPEC MOTION GATE OK') {
        throw "spec motion gate missing/failed - see $buildLog"
    }
    if ($logTxt -notmatch 'POS_KFS GATE OK: \d+/\d+ character layers carry') {
        throw "pos_kfs gate missing/failed - see $buildLog"
    }
    if ($logTxt -match 'POS_KFS GATE FAIL|SPEC MOTION GATE FAIL') {
        throw "pos_kfs / motion gate FAILED - see $buildLog"
    }
    Write-Host "BUILD GATE OK: failures=0 + ZERO-WOBBLE GATE OK (0deg / 0hop / 0lean / constant scale / no motion blur) + POS_KFS GATE OK (4 original-MV motion families only, dx=dy=0 on holds)"
}
if (-not (Test-Path $aep)) { throw "missing aep $aep" }

# ------------------------------------------------------------------ 2) aerender -> temp mov
if (-not $SkipRender) {
    if (Test-Path $tmp) { Remove-Item $tmp -Force }
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $prevEA = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    & $ae -project $aep -comp "CHORUS2_V2_MASTER" -s $Start -e $End -output $tmp 2>&1 |
        Tee-Object -FilePath (Join-Path $outDir 'aerender_chorus2_v2_log.txt')
    $aeCode = $LASTEXITCODE
    $ErrorActionPreference = $prevEA
    $sw.Stop()
    Write-Host ("aerender exit={0} elapsed={1:N1}s" -f $aeCode, $sw.Elapsed.TotalSeconds)
    if (-not (Test-Path $tmp)) { throw "render produced nothing at $tmp" }
    Write-Host ("render bytes = {0:N0}" -f (Get-Item $tmp).Length)
}

$verifyOnly = $false
if (-not (Test-Path $tmp)) {
    if ($SkipRender -and (Test-Path $final)) {
        $verifyOnly = $true
        Write-Host "verify-only run: re-asserting the existing $final"
    } else {
        throw "no rendered mov at $tmp"
    }
}

# ------------------------------------------------------------------ 3) mux (audio starts at 149.625 s)
if (-not $verifyOnly) {
    $aff = @('-y', '-v', 'error', '-i', $tmp,
             '-ss', '149.625', '-t', '26.875', '-i', $audio,
             '-map', '0:v:0', '-map', '1:a:0', '-dn', '-map_metadata', '-1',
             '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-r', '24',
             '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2',
             '-movflags', '+faststart')
    if (-not $full) { $aff += @('-frames:v', "$frames") }
    $aff += @('-shortest', $final)
    & $ffmpeg @aff
    if ($LASTEXITCODE -ne 0) { throw "ffmpeg mux failed" }

    # ------------------------------------------------------------------ 4) drop the temp .mov
    Remove-Item $tmp -Force
    if (Test-Path $tmp) { throw "temporary mov still present at $tmp" }
    Write-Host "muxed -> $final ; temporary .mov deleted"
}

# ------------------------------------------------------------------ 5) hard assertions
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
if ([int]$v.nb_read_frames -ne $frames) { throw "nb_read_frames != $frames ($($v.nb_read_frames))" }
if ([int]$v.width -ne 1920 -or [int]$v.height -ne 1080) { throw "resolution != 1920x1080" }
if ($v.r_frame_rate -ne '24/1') { throw "fps != 24/1 ($($v.r_frame_rate))" }
if ($v.codec_name -ne 'h264') { throw "video codec != h264 ($($v.codec_name))" }
if ($v.pix_fmt -ne 'yuv420p') { throw "pix_fmt != yuv420p ($($v.pix_fmt))" }
if ($aud.codec_name -ne 'aac') { throw "audio codec != aac ($($aud.codec_name))" }
if ([int]$aud.sample_rate -ne 48000) { throw "audio sample rate != 48000 ($($aud.sample_rate))" }
if ([int]$aud.channels -ne 2) { throw "audio channels != 2 ($($aud.channels))" }
Write-Host ("ASSERTIONS PASSED: 2 streams (h264 yuv420p + aac) / {0} frames / {1}x{2} / {3} / {4:N3}s / {5:N1} MB" -f `
    $v.nb_read_frames, $v.width, $v.height, $v.r_frame_rate, [double]$fm.duration, ((Get-Item $final).Length / 1MB))

# ------------------------------------------------------------------ 6) comparison sheet
if ($full -and -not $SkipCompare -and -not $Test) {
    & "python" -X utf8 (Join-Path $v2 'make_compare_chorus2.py')
    if ($LASTEXITCODE -ne 0) { throw "compare sheet failed" }
}
# ------------------------------------------------------------------ 7) zero-temp gate
$left = @(Get-ChildItem -Path $root -Recurse -Filter '_tmp_*.mov' -File -ErrorAction SilentlyContinue)
if ($left.Count -ne 0) { throw ("leftover temp mov: " + (($left | ForEach-Object { $_.FullName }) -join '; ')) }
Write-Host "ZERO-TEMP GATE OK: 0 _tmp_*.mov anywhere in the workspace"

Write-Host "VERIFY OK -> $finalName"
exit 0
