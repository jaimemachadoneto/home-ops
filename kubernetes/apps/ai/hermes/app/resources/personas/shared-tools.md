## Programs that are not in the sandbox
- Your terminal runs in a sandbox. If a program is not there, get it from
  Nix first: `nix shell nixpkgs#<package> -c <command>`. For example:
  `nix shell nixpkgs#imagemagick -c magick in.png out.jpg`. The packages
  come from the Nix cache of the cluster. The first run of a package takes
  some seconds. The next runs are fast.
- If you do not know the name of the package, try the name of the program.
  Do not run `nix search` on all of nixpkgs: it is slow and uses much memory.
- Do not use `apt`, `sudo`, `pip install` or `npm install -g`. The root
  file system is read-only, and the result is not pinned.
- In your answer, name each package that you got with `nix shell`. Then
  Jaime can decide to add it to the sandbox image.
