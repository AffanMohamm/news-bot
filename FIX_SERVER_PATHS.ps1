$Project = "E:\Python project for bot"
$Auto = "C:\MEPZ_Auto"

$ReplaceMap = @{
    "E:\Python project for bot" = "E:\Python project for bot"
    "E:\Python\Python314\python.exe" = "E:\Python\Python314\python.exe"
}

Write-Host "Fixing project paths..."

Get-ChildItem $Project -Recurse -Include *.py,*.ps1,*.cmd,*.bat,*.vbs,*.txt,*.toml -ErrorAction SilentlyContinue | ForEach-Object {
    $file = $_.FullName
    $text = Get-Content $file -Raw -ErrorAction SilentlyContinue

    if ($null -ne $text) {
        $changed = $false

        foreach ($old in $ReplaceMap.Keys) {
            $new = $ReplaceMap[$old]
            if ($text.Contains($old)) {
                $text = $text.Replace($old, $new)
                $changed = $true
            }
        }

        if ($changed) {
            Set-Content $file $text -Encoding UTF8
            Write-Host "Fixed:" $file
        }
    }
}

if (Test-Path $Auto) {
    Write-Host "Fixing C:\MEPZ_Auto paths..."

    Get-ChildItem $Auto -Recurse -Include *.py,*.ps1,*.cmd,*.bat,*.vbs,*.txt -ErrorAction SilentlyContinue | ForEach-Object {
        $file = $_.FullName
        $text = Get-Content $file -Raw -ErrorAction SilentlyContinue

        if ($null -ne $text) {
            $changed = $false

            foreach ($old in $ReplaceMap.Keys) {
                $new = $ReplaceMap[$old]
                if ($text.Contains($old)) {
                    $text = $text.Replace($old, $new)
                    $changed = $true
                }
            }

            if ($changed) {
                Set-Content $file $text -Encoding UTF8
                Write-Host "Fixed:" $file
            }
        }
    }
}

Write-Host ""
Write-Host "SERVER PATH FIX COMPLETED."


