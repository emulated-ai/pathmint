from pathmint import GenerationSettings, build_standalone_package


def main() -> None:
    result = build_standalone_package(
        "examples/live-widget-api.json",
        "dist",
        "widget_standalone",
        version="0.2.0",
        settings=GenerationSettings(
            http_backend="aiohttp",
            model_backend="msgspec",
        ),
        include_runtime=True,
    )
    print(result.package_root)
    print(result.manifest_path)
    print(result.used_inline_runtime)


if __name__ == "__main__":
    main()
