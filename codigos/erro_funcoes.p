fn soma(a: int, b: int) -> int {
    return a + b;
}

fn log(x: int) {
    println("{}", x);
}

fn main() -> int {
    let r: int;
    r = naoexiste(1);
    r = log(5) + 1;
    r = soma(1, 2, 3);
    log(1, 2);
    return r;
}
