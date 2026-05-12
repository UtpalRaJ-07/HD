param(
    [string]$ApiBase = "https://cylinderyasset.tebs.co.in",
    [string]$RecordingsDir = "d:\human detector\HUMDETECTOR",
    [string]$ZipName
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $RecordingsDir)) {
    throw "Recordings directory not found: $RecordingsDir"
}

if ($ZipName) {
    $zip = Get-ChildItem -Path $RecordingsDir -Filter $ZipName -File -Recurse | Select-Object -First 1
}
else {
    $zip = Get-ChildItem -Path $RecordingsDir -Filter *.zip -File -Recurse |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
}

if (-not $zip) {
    throw "No .zip file found in $RecordingsDir"
}

$captureDate = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss")
$uploadUrl = "{0}/api/Video/UploadZipFile" -f $ApiBase.TrimEnd('/')

Write-Output ("Uploading: " + $zip.FullName)
Write-Output ("CaptureDate: " + $captureDate)

$response = curl.exe -sS -X POST $uploadUrl \
-H "accept: */*" \
-F "FileStream=@$($zip.FullName);type=application/x-zip-compressed" \
-F "Ext=zip" \
-F "CaptureDate=$captureDate"

Write-Output ("Response: " + $response)
