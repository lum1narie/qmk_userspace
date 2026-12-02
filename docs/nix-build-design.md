# QMK userspace の Nix ビルド設計

QMK のソースとサブモジュールは Nix ストアに置いたまま使い、QMK が書き込むディレクトリだけをビルド用に作る。devShell に入らずに行うビルドは `nix build` を使い、対話作業には `nix develop` を使う。どちらのビルドも `just` のレシピから実行し、リポジトリ内で Git が無視する `.cache/qmk/firmware/` 配下から成果物を取得する。以下のコマンドと出力パスは実装後の仕様を示す。

## QMK のソースと書き込み先

[`flake.nix`](../flake.nix) の `qmkFirmware` input と [`flake.lock`](../flake.lock) を両方の動線で共有する。使用する QMK は `261e936c14c7b732a2fd6c9bd2a5ac4f405a987f` で、現在と同じくサブモジュールを含む。ビルドツールは同じ flake の nixpkgs から取り、ホストは現行構成と同じ `x86_64-linux` を対象にする。

現行の `shellHook` は、シェルに入るたびに QMK 一式を一時ディレクトリにコピーして書き込み可能にする。固定リビジョンの QMK では、`BUILD_DIR` を変更しても、通常のビルドはファームウェアを QMK と userspace の両ルートにも出力する。そこで、実体のある書き込み可能な QMK ルートを作り、その直下のソース項目だけをストアへのシンボリックリンクとして並べる。`lib` 配下のサブモジュールも同じリンクから参照できる。これで必要なのはルート直下のリンク作成だけになり、ストアのソースを直接使うための QMK パッチも要らない。根拠は固定リビジョンの [ビルドルール](https://github.com/qmk/qmk_firmware/blob/261e936c14c7b732a2fd6c9bd2a5ac4f405a987f/builddefs/common_rules.mk#L187) にある。

- **`nix develop`** はシェルごとにこの QMK ルートを作り、`QMK_FIRMWARE` をその場所、`QMK_USERSPACE` を作業中のチェックアウトに設定する。シェルには `just`、QMK CLI、AVR・ARM ツールチェーン、書き込み用ツールを用意する。対話シェルでのビルドにはチェックアウト上の編集が反映される。
- **`nix build`** のビルダーは Nix の作業領域内に同じ構造の QMK ルートを作る。userspace にも書き込み可能なルートを作り、`qmk.json`、`keyboards`、`layouts`、`users` などを flake のソーススナップショットからリンクする。QMK 用ルートをカレントディレクトリと `QMK_HOME` に、userspace 用ルートを `QMK_USERSPACE` に使う。`BUILD_DIR` と QMK CLI の設定・キャッシュも作業領域に置く。入力の取得は Nix に任せ、ビルダーはサンドボックス内でコンパイルだけを行う。

ビルダーの依存関係には QMK CLI、Python、GNU Make、AVR GCC・binutils・libc、ARM 組み込みツールチェーンを宣言する。現行シェルと同様、クロスコンパイラを呼ぶ前にホスト用の `NIX_CFLAGS_COMPILE`、`NIX_CXXFLAGS_COMPILE`、`NIX_LDFLAGS` を外す。Nix ビルドでは `SKIP_VERSION=yes` を渡し、QMK が生成するバージョンヘッダーのビルド日時を固定する。

## ビルドの実行と成果物の場所

```sh
# devShell の外で全キーマップをビルド
just build

# devShell の外でキーボードとキーマップを指定
just build-target ergodox_ez/base lum1narie

# nix develop で入った対話シェルで個別にビルド
just build-dev ergodox_ez/base lum1narie
```

リポジトリルートの `justfile` にレシピを定義し、同じ場所を基準に入力と出力のパスを解決する。devShell の外で使うツールは Nix と `just`。保存先の作成とビルドの呼び出しはレシピ内で行う。[Just のレシピ作業ディレクトリ](https://just.systems/man/en/working-directory.html)

- `just build` は `nix build .` を実行し、`--out-link` で `.cache/qmk/firmware/all` に出力をリンクする。
- `just build-target <keyboard> <keymap>` は `nix build --impure --file ./firmware.nix` を使い、`--argstr keyboard` と `--argstr keymap` で両引数を渡して `package` をビルドする。`--out-link` には `.cache/qmk/firmware/targets/<keyboard>/<keymap>` を指定する。
- `just build-dev <keyboard> <keymap>` は devShell の `$QMK_FIRMWARE` から `qmk compile` を実行する。レシピは作業中のチェックアウトにあるソースをリンクした書き込み可能な userspace ルートと `BUILD_DIR` を一時領域に用意する。コンパイルが成功したら、生成したファームウェアを `.cache/qmk/firmware/dev/<keyboard>/<keymap>/` に置く。

個別レシピの出力パスには引数で指定した名前を使う。`<keyboard>` の `/` は QMK のキーボード名の区切りとして扱い、絶対パスや `..` など、出力先を逸脱できる指定は拒否する。`<keymap>` は単一のディレクトリ名とする。全件と個別の保存先を固定しておくことで、個別ビルドを実行しても全件の成果物を同じパスから参照できる。

Nix のビルド結果の実体はストアにあり、リポジトリ内の出力リンクから参照する。`.cache/qmk/firmware/` には既存の [`.gitignore`](../.gitignore) の `.cache/` ルールが適用される。[Nix の `nix build` リファレンス](https://nix.dev/manual/nix/2.31/command-ref/new-cli/nix3-build.html)

## Nix のビルド対象

`packages.x86_64-linux.default` は全件用の derivation を公開する。選択用の `firmware.nix` はリポジトリの flake を `builtins.getFlake` で読み、`--argstr` で受け取った文字列を flake 内の同じビルダー関数に渡し、derivation を `package` 属性で返す。`--file` によるローカル評価でも、ビルダーに渡る入力は flake のスナップショットとロック済み input にそろえる。選択には両方の引数を要求し、片方だけの指定や一覧に存在しない組み合わせにはエラーを返す。両モードともビルドの依存関係は derivation 自体に持たせる。

ビルダーは userspace の `keyboards/**/keymaps/<keymap>/` と `layouts/<layout>/<keymap>/` から、直下に `keymap.c` または `keymap.json` があるディレクトリを列挙する。[`qmk.json`](../qmk.json) の `build_targets` にある組み合わせと、登録された単体の Configurator JSON も取り込む。ディレクトリ内の JSON キーマップはディレクトリ名をキーマップ名として使い、`rules.mk` や `config.h` と一緒にビルドする。`users/` は共有ソースとして参照する。

キーボード名は固定 QMK の定義とエイリアスで正規化する。キーマップに対応する明示登録や JSON の `keyboard` があれば対象の機種を特定できる。未登録の C キーマップでは、配置先自体が有効なキーボードならその機種、共通の親ディレクトリなら継承する機種、共通レイアウトなら QMK の `community_layouts` が対応する機種を使う。選択モードは同じ一覧から正規化したキーボード名とキーマップ名が一致する組を選ぶ。対応する機種を特定できないソース、userspace にソースのない登録、または同じ組に異なるソースや設定が対応する場合は、対象名と理由を示して失敗する。ソース・設定・対象が一致する重複は一件にまとめる。[固定 QMK のキーマップ探索](https://github.com/qmk/qmk_firmware/blob/261e936c14c7b732a2fd6c9bd2a5ac4f405a987f/lib/python/qmk/keymap.py#L330)

ディレクトリ型のビルドは QMK CLI と同じ `builddefs/build_keyboard.mk` の通常ターゲットを使い、`MAIN_KEYMAP_PATH_1` から `MAIN_KEYMAP_PATH_5` を列挙した userspace ディレクトリに設定する。同名の上流キーマップがある場合も一覧で選んだソースでコンパイルし、通常のサイズ検査を実行する。単体の Configurator JSON には QMK CLI のファイル指定を使う。ターゲットごとに独立した作業ルートと中間出力先を割り当て、QMK が userspace 用ルートに生成したファームウェアを `$out/firmware/<keyboard>/<keymap>/` に納める。コンパイルの失敗や成果物の欠落が一件でもあればビルド全体を失敗させる。[固定 QMK の CLI が生成する Make の引数](https://github.com/qmk/qmk_firmware/blob/261e936c14c7b732a2fd6c9bd2a5ac4f405a987f/lib/python/qmk/build_targets.py#L95)

全件ビルドは一つのストア出力にまとめる。現在のキーマップ構成で `just build` を実行すると、次の二つのパスから成果物を参照できる。

```text
.cache/qmk/firmware/all/firmware/ergodox_ez/base/lum1narie/ergodox_ez_base_lum1narie.hex
.cache/qmk/firmware/all/firmware/ergodox_ez/base/shingeta_skk/ergodox_ez_base_shingeta_skk.hex
```

`just build-target ergodox_ez/base lum1narie` では `.cache/qmk/firmware/targets/ergodox_ez/base/lum1narie/firmware/ergodox_ez/base/lum1narie/ergodox_ez_base_lum1narie.hex` に対象の一件を出力する。`just build-dev ergodox_ez/base lum1narie` の出力は `.cache/qmk/firmware/dev/ergodox_ez/base/lum1narie/ergodox_ez_base_lum1narie.hex` に置く。Nix のキャッシュは全件または選択した組の単位で効く。全件のキャッシュが無効になった場合、その全件ビルドでは再度すべてをコンパイルする。

## 実装時の確認

1. devShell の外で `just build` を一度実行すると所定のパスに HEX が二つそろい、各キーマップの `just build-target` は対応する一つだけを所定のパスに出力することを確認する。個別ビルド後も全件の成果物を参照でき、出力先が Git の除外対象になることを確認する。全件と個別の同一ターゲットの成果物を比較し、QMK のフラッシュ容量検査も通ることを確認する。
2. `qmk.json` に登録していないキーマップを検証用に追加し、全件ビルドに入り選択もできることを確認する。上流と同名の userspace キーマップ、片方だけの引数、未知の組み合わせ、出力先を逸脱する引数も確認する。
3. QMK ルートのソース項目が固定 input へのリンクであること、Nix ビルダーの書き込みが作業領域と `$out` に収まることを確認する。`nix develop` では `just build-dev` で両キーマップをビルドし、チェックアウト上の編集が反映され、成果物を所定のパスから取得できることを確認する。
