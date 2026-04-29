{ pkgs ? import <nixpkgs> {} }:

let
  gns3fy = pkgs.python3Packages.buildPythonPackage rec {
    pname = "gns3fy";
    version = "0.8.0";

    pyproject = true;

    nativeBuildInputs = [ pkgs.python3Packages.poetry-core ];

    src = pkgs.python3Packages.fetchPypi {
      inherit pname version;
      sha256 = "sha256-lh5C14nFFU5djdHhhWxLalXWphHNgtoBz3DBs1G/26w="; 
    };

    # заменяем тяжелый poetry на легкий poetry-core
    postPatch = ''
      substituteInPlace pyproject.toml \
        --replace-fail 'poetry.masonry.api' 'poetry.core.masonry.api' \
        --replace-fail 'requires = ["poetry>=1.0"]' 'requires = ["poetry-core"]'
    '';

    propagatedBuildInputs = with pkgs.python3Packages; [
      requests
      pydantic
      tabulate
    ];

    doCheck = false;
    dontCheckRuntimeDeps = true;
  };
in
pkgs.mkShell {
  buildInputs = with pkgs; [
    (python3.withPackages (ps: with ps; [
      gns3fy
      requests
      pydantic
      tabulate
    ]))
  ];

  shellHook = ''
    echo "--- SDN Lab Development Environment ---"
    echo "GNS3fy is ready. Docker access is required for image loading."
  '';
}