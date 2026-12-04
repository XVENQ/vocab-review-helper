# OCR test: Windows.Media.Ocr via Completed-callback (no reflection, no Add-Type)
$ErrorActionPreference = "Stop"
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]

function AwaitOp($op) {
    $script:opDone = $false
    $op.Completed = { param($info, $status) $script:opDone = $true; $script:opInfo = $info }
    while (-not $script:opDone) { Start-Sleep -Milliseconds 50 }
    return $script:opInfo.GetResults()
}

$lang = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | Where-Object { $_.LanguageTag -match "^en" } | Select-Object -First 1
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
Write-Output ("OCR engine: " + $lang.LanguageTag + " ready=" + ($null -ne $engine))

$img = "C:\Users\xuenc\Documents\专升本考试真题和模拟题扫描件\IMG_20261105_211703.jpg"
$file = AwaitOp ([Windows.Storage.StorageFile]::GetFileFromPathAsync($img))
$stream = AwaitOp ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read))
$decoder = AwaitOp ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream))
$bitmap = AwaitOp ($decoder.GetSoftwareBitmapAsync())
$result = AwaitOp ($engine.RecognizeAsync($bitmap))
Write-Output ("chars: " + $result.Text.Length)
Write-Output ($result.Text.Substring(0, [Math]::Min(500, $result.Text.Length)))
