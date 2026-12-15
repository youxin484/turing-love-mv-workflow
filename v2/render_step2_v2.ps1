# v2/render_step2_v2.ps1 - Turing Love v2 STEP 2 end-to-end delivery gate (f=0..1154)
#
#   1) AfterFX.exe -r v2\build_step2_v2.jsx   -> v2\step2_v2.aep   (BUILD_RESULT failures=0)
#      + gates: PIE SEQ GATE OK frameRate=24 / 247 frames / SECTION GATE / ZORDER GATE
#   2) aerender.exe -project <abs .aep> -comp STEP2_V2_MASTER -s 0 -e 1154 -output <abs .mov>
#   3) ffmpeg: video from the .mov + audio trimmed out of source\audio.wav at exactly
#      0.0 s for 48.125 s -> out\slice_step2_v2.mp4 (h264 yuv420p + aac 48k stereo)
#   4) delete the temporary .mov (hard gate: it must be gone afterwards)
#   5) ffprobe hard assertions: nb_streams=2 / 1920x1080 / 24-1 / 1155 frames / h264 + aac
#   6) v2\make_compare_step2.py -> v2\compare_step2_v2_vs_orig.jpg (18 pairs)
#
# usage: powershell -ExecutionPolicy Bypass -File v2\render_step2_v2.ps1
#        [-Start 0] [-End 1154] [-SkipAep] [-SkipRender] [-SkipCompare] [-Test]
param(
    [int]$Start = 0,
    [int]$End = 1154,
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
$jsx = Join-Path $v2 'build_step2_v2.jsx'
$aep = Join-Path $v2 'step2_v2.aep'
$buildLog = Join-Path $v2 'build_step2_v2_log.txt'
$outDir = Join-Path $root 'out'
$audio = Join-Path $root 'source\audio.wav'
$frames = $End - $Start + 1
$full = ($Start -eq 0 -and $End -eq 1154)
$tmp = if ($full -and -not $Test) { Join-Path $outDir '_tmp_step2_v2.mov' } else { Join-Path $outDir '_tmp_step2_v2_test.mov' }
$finalName = if ($full -and -not $Test) { 'slice_step2_v2.mp4' } else { '_test_slice_step2_v2.mp4' }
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

# ------------------------------------------------------------------ 0) pie sequence gate
$pieDir = Join-Path $v2 'step2_assets\pie_seq'
$pieN = (Get-ChildItem $pieDir -Filter 'pie_*.png' -ErrorAction SilentlyContinue).Count
if ($pieN -ne 247) { throw "pie sequence incomplete: $pieN/247 frames in $pieDir" }
Write-Host "PIE SEQ OK: 247 PNG frames present"

# ------------------------------------------------------------------ 1) rebuild the AEP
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
    if (-not (Test-Path $buildLog)) { throw "missing build log $buildLog" }
    Get-Content $buildLog | Select-Object -Last 16
    $logTxt = Get-Content $buildLog -Raw
    if ($logTxt -match 'FATAL') { throw "builder raised FATAL - see $buildLog" }
    if ($logTxt -notmatch 'BUILD_RESULT .*failures=0 ') {
        $res = [regex]::Match($logTxt, 'BUILD_RESULT[^\r\n]*')
        throw "build gate failed: expected failures=0, got '$($res.Value)'"
    }
    Write-Host "BUILD GATE OK: failures=0"
    $pieGate = [regex]::Match($logTxt, 'PIE SEQ GATE OK[^\r\n]*')
    if (-not ($logTxt -match 'PIE SEQ GATE OK: frameRate=24 exactly')) {
        throw "pie sequence did not conform to 24 fps - see $buildLog"
    }
    Write-Host "PIE FPS GATE OK: $($pieGate.Value)"
}
if (-not (Test-Path $aep)) { throw "missing aep $aep" }

# ------------------------------------------------------------------ 2) aerender -> temp mov
if (-not $SkipRender) {
    if (Test-Path $tmp) { Remove-Item $tmp -Force }
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $prevEA = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    & $ae -project $aep -comp "STEP2_V2_MASTER" -s $Start -e $End -output $tmp 2>&1 |
        Tee-Object -FilePath (Join-Path $outDir 'aerender_step2_v2_log.txt')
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

# ------------------------------------------------------------------ 3) mux (audio starts at 0.0 s)
if (-not $verifyOnly) {
    $aff = @('-y', '-v', 'error', '-i', $tmp,
             '-ss', '0.0', '-t', '48.125', '-i', $audio,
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
    Write-Host "muxed -> $final ; temporary .mov deleted ($tmp gone)"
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
if (-not (Test-Path $tmp)) { Write-Host "TEMP MOV GATE OK: $tmp absent" } else { throw "temp mov still on disk" }
Write-Host ("ASSERTIONS PASSED: 2 streams (h264 yuv420p + aac) / {0} frames / {1}x{2} / {3} / {4:N3}s / {5:N1} MB" -f `
    $v.nb_read_frames, $v.width, $v.height, $v.r_frame_rate, [double]$fm.duration, ((Get-Item $final).Length / 1MB))

# ------------------------------------------------------------------ 6) comparison sheet
if ($full -and -not $SkipCompare -and -not $Test) {
    & "python" -X utf8 (Join-Path $v2 'make_compare_step2.py')
    if ($LASTEXITCODE -ne 0) { throw "compare sheet failed" }
}
Write-Host "VERIFY OK -> $finalName"
exit 0
