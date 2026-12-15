# v2/render_step3_v2.ps1 - Turing Love v2 STEP 3 end-to-end delivery gate
#
# TWO contiguous, frame-locked slices out of ONE asset pipeline and ONE .aep:
#
#   STEP 3A  STEP3A_V2_MASTER  global f1800..2530  731 frames  30.458333 s  audio -ss 75.000
#            -> out\slice_step3a_v2.mp4  +  v2\compare_step3a_v2_vs_orig.jpg  (18 pairs)
#   STEP 3B  STEP3B_V2_MASTER  global f4236..4565  330 frames  13.750000 s  audio -ss 176.500
#            -> out\slice_step3b_v2.mp4  +  v2\compare_step3b_v2_vs_orig.jpg  (12 pairs)
#
# Per slice:
#   1) aerender.exe -project <abs .aep> -comp <name> -s 0 -e <last> -output <abs .mov>
#   2) ffmpeg: video from the .mov + audio trimmed out of source\audio.wav at the song
#      offset -> out\slice_step3X_v2.mp4 (h264 yuv420p + aac 48k stereo)
#   3) delete the temporary .mov (hard gate: it must be gone afterwards)
#   4) ffprobe hard assertions: nb_streams=2 / 1920x1080 / 24-1 / exact frame count / h264+aac
#   5) python -X utf8 v2\make_compare_step3.py --slice X (numeric gates: bubble padding,
#      track-matte windows dense, shared-stage silhouettes)
#
# usage: powershell -NoProfile -ExecutionPolicy Bypass -File "F:\...\v2\render_step3_v2.ps1"
#        [-Only both|3a|3b] [-SkipAep] [-SkipAssets] [-SkipRender] [-SkipCompare] [-Test]
param(
    [string]$Only = 'both',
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
$jsx = Join-Path $v2 'build_step3_v2.jsx'
$aep = Join-Path $v2 'step3_v2.aep'
$buildLog = Join-Path $v2 'build_step3_v2_log.txt'
$assetDir = Join-Path $v2 'step3_assets'
$maniPath = Join-Path $v2 'step3_assets_manifest.json'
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

$slices = @(
    @{ key = '3a'; comp = 'STEP3A_V2_MASTER'; start = 0; end = 730; frames = 731
       dur = '30.458333'; astart = '75.000'; mp4 = 'slice_step3a_v2.mp4'
       mov = '_tmp_step3a_v2.mov'; log = 'aerender_step3a_v2_log.txt'
       expect = 731 },
    @{ key = '3b'; comp = 'STEP3B_V2_MASTER'; start = 0; end = 329; frames = 330
       dur = '13.750000'; astart = '176.500'; mp4 = 'slice_step3b_v2.mp4'
       mov = '_tmp_step3b_v2.mov'; log = 'aerender_step3b_v2_log.txt'
       expect = 330 }
)
if ($Only -ne 'both') { $slices = @($slices | Where-Object { $_.key -eq $Only }) }
if ($slices.Count -eq 0) { throw "bad -Only '$Only' (both|3a|3b)" }

# ------------------------------------------------------------------ 0) asset pipeline gate
if (-not $SkipAssets) {
    if (-not (Test-Path $maniPath)) { throw "missing $maniPath (run v2\build_step3_assets.py)" }
    $pngs = (Get-ChildItem $assetDir -Filter '*.png' -ErrorAction SilentlyContinue).Count
    $mani = Get-Content $maniPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $props = @($mani.plates.PSObject.Properties)
    $entries = $props.Count
    $genFiles = @($props | Where-Object { $_.Value.file -like '*step3_assets*' } |
                  ForEach-Object { Split-Path -Leaf $_.Value.file } | Sort-Object -Unique)
    $origFiles = @($props | Where-Object { $_.Value.file -like '*orig_crops*' } |
                   ForEach-Object { Split-Path -Leaf $_.Value.file } | Sort-Object -Unique)
    $missing = @($genFiles | Where-Object { -not (Test-Path (Join-Path $assetDir $_)) })
    if ($missing.Count -gt 0) { throw "manifest lists missing plates: $($missing -join ', ')" }
    if ($pngs -ne $genFiles.Count) { throw "asset folder has $pngs PNGs but the manifest lists $($genFiles.Count)" }
    Write-Host ("ASSET GATE OK: {0} plate entries = {1} generated PNGs + {2} orig crops, {3} PNGs in step3_assets" -f `
        $entries, $genFiles.Count, $origFiles.Count, $pngs)
}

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
    Get-Content $buildLog -Encoding UTF8 | Select-Object -Last 14
    $logTxt = Get-Content $buildLog -Raw -Encoding UTF8
    if ($logTxt -match 'FATAL') { throw "builder raised FATAL - see $buildLog" }
    if ($logTxt -notmatch 'BUILD_RESULT .*failures=0 ') {
        $res = [regex]::Match($logTxt, 'BUILD_RESULT[^\r\n]*')
        throw "build gate failed: expected failures=0, got '$($res.Value)'"
    }
    if ($logTxt -notmatch 'A SECTION GATE OK') { throw "STEP3A section gate missing - see $buildLog" }
    if ($logTxt -notmatch 'B SECTION GATE OK') { throw "STEP3B section gate missing - see $buildLog" }
    if ($logTxt -notmatch 'A ZORDER GATE OK') { throw "STEP3A z-order gate missing - see $buildLog" }
    if ($logTxt -notmatch 'B ZORDER GATE OK') { throw "STEP3B z-order gate missing - see $buildLog" }
    $br = [regex]::Match($logTxt, 'BUILD_RESULT[^\r\n]*').Value
    Write-Host "BUILD GATE OK: $br"
} 
if (-not (Test-Path $aep)) { throw "missing aep $aep" }

# ------------------------------------------------------------------ per slice
foreach ($s in $slices) {
    $tmp = Join-Path $outDir $s.mov
    $final = Join-Path $outDir $s.mp4
    Write-Host ""
    Write-Host ("--- STEP {0}: {1} f{2}..f{3} ({4} frames, {5} s) -> {6}" -f `
        $s.key.ToUpper(), $s.comp, $s.start, $s.end, $s.frames, $s.dur, $s.mp4)

    # 2) aerender -> temp mov
    if (-not $SkipRender) {
        if (Test-Path $tmp) { Remove-Item $tmp -Force }
        $sw = [Diagnostics.Stopwatch]::StartNew()
        $prevEA = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        & $ae -project $aep -comp $s.comp -s $s.start -e $s.end -output $tmp 2>&1 |
            Tee-Object -FilePath (Join-Path $outDir $s.log)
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
            Write-Host "verify-only run: re-asserting the existing $($s.mp4)"
        } else {
            throw "no rendered mov at $tmp"
        }
    }

    # 3) mux (song offset comes from the global frame start of the slice)
    if (-not $verifyOnly) {
        $aff = @('-y', '-v', 'error', '-i', $tmp,
                 '-ss', $s.astart, '-t', $s.dur, '-i', $audio,
                 '-map', '0:v:0', '-map', '1:a:0', '-dn', '-map_metadata', '-1',
                 '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-r', '24',
                 '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2',
                 '-frames:v', "$($s.frames)", '-movflags', '+faststart', '-shortest', $final)
        & $ffmpeg @aff
        if ($LASTEXITCODE -ne 0) { throw "ffmpeg mux failed for $($s.mp4)" }

        # 4) drop the temp .mov
        Remove-Item $tmp -Force
        if (Test-Path $tmp) { throw "temporary mov still present at $tmp" }
        Write-Host "muxed -> $final ; temporary .mov deleted ($tmp gone)"
    }

    # 5) hard assertions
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

    # 6) comparison sheet + numeric visual gates
    if (-not $SkipCompare) {
        & $py -X utf8 (Join-Path $v2 'make_compare_step3.py') --slice $s.key
        if ($LASTEXITCODE -ne 0) { throw "compare sheet failed for step $($s.key)" }
    }
}

Write-Host ""
Write-Host "VERIFY OK -> slice_step3a_v2.mp4 ($((Get-Item (Join-Path $outDir 'slice_step3a_v2.mp4')).Length/1MB) MB) + slice_step3b_v2.mp4 ($((Get-Item (Join-Path $outDir 'slice_step3b_v2.mp4')).Length/1MB) MB)"
Write-Host "SHEETS -> v2\compare_step3a_v2_vs_orig.jpg + v2\compare_step3b_v2_vs_orig.jpg"
exit 0
