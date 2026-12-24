Option Explicit
Dim shell, fso, root, candidates, candidate, found, localApp, progFiles, userProf, pyExe, command
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
localApp = shell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
progFiles = shell.ExpandEnvironmentStrings("%ProgramFiles%")
userProf = shell.ExpandEnvironmentStrings("%USERPROFILE%")

candidates = Array( _
    root & "\.venv\Scripts\pythonw.exe", _
    userProf & "\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\pythonw.exe", _
    localApp & "\Programs\Python\Python313\pythonw.exe", _
    localApp & "\Programs\Python\Python312\pythonw.exe", _
    localApp & "\Programs\Python\Python311\pythonw.exe", _
    localApp & "\Programs\Python\Python310\pythonw.exe", _
    progFiles & "\Python313\pythonw.exe", _
    progFiles & "\Python312\pythonw.exe", _
    progFiles & "\Python311\pythonw.exe", _
    progFiles & "\Python310\pythonw.exe" _
)

found = ""
For Each candidate In candidates
    If fso.FileExists(candidate) Then
        pyExe = Left(candidate, Len(candidate) - 5) & ".exe"
        If fso.FileExists(pyExe) Then
            If shell.Run(Chr(34) & pyExe & Chr(34) & " -c ""import PIL, reportlab, numpy, pypdfium2""", 0, True) = 0 Then
                found = candidate
                Exit For
            End If
        End If
    End If
Next

If found = "" Then
    If MsgBox("TNCSC ID Card Studio needs first-time setup on this PC." & vbCrLf & vbCrLf & "Run Setup.bat now?", vbYesNo + vbQuestion, "TNCSC ID Card Studio") = vbYes Then
        shell.CurrentDirectory = root
        shell.Run Chr(34) & root & "\Setup.bat" & Chr(34), 1, False
    End If
    WScript.Quit 0
End If

shell.CurrentDirectory = root
command = Chr(34) & found & Chr(34) & " " & Chr(34) & root & "\app.py" & Chr(34)
shell.Run command, 0, False
