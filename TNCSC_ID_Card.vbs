' Silent Windows launcher for TNCSC ID Card Studio v2.0
Option Explicit

Dim fso, shell, appDir, pyw, py, appPy, setupBat
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

appDir = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = appDir

pyw = fso.BuildPath(appDir, ".venv\Scripts\pythonw.exe")
py = fso.BuildPath(appDir, ".venv\Scripts\python.exe")
appPy = fso.BuildPath(appDir, "app.py")
setupBat = fso.BuildPath(appDir, "Setup.bat")

If fso.FileExists(pyw) Then
    shell.Run """" & pyw & """ """ & appPy & """", 0, False
ElseIf fso.FileExists(py) Then
    shell.Run """" & py & """ """ & appPy & """", 0, False
Else
    shell.Run """" & setupBat & """", 1, False
End If
