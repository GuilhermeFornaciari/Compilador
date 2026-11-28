fn soma(a: int, b: int) -> int {
    return a + b;
}

fn msg() -> char {
    return 1;
}

fn vazia() {
    return 1;
}

fn main() -> int {
    let i, k: int;
    let f: float;
    let c: char;

    i = f;
    f = c;
    c = 2;
    k = 2.5;
    if f { i = 1; }
    while c { i = 2; }
    i = soma(i, f);
    i = soma(i);
    return f;
}
