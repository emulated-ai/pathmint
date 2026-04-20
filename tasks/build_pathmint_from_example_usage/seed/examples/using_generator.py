from pathmint import (
    GenerationSettings,
    Generator,
    load_openapi_document,
    validate_openapi,
)


def main() -> None:
    document = load_openapi_document("examples/basic-widget-api.json")
    validate_openapi(document)

    settings = GenerationSettings(
        http_backend="native",
        model_backend="native",
        timeout_seconds=15,
    )
    generator = Generator(settings)
    package_root = generator.write_package(
        document,
        "build/generated",
        "widget_client",
    )
    print(package_root)


if __name__ == "__main__":
    main()
