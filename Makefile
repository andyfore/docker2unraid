.PHONY: build test tidy clean

BINARY := bin/docker2unraid

build:
	go build -o $(BINARY) ./cmd/docker2unraid

test:
	go test ./...

tidy:
	go mod tidy

clean:
	rm -rf bin/ out/

run-help: build
	./$(BINARY) --help
