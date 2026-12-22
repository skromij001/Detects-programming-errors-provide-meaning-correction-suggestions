# Error Detector for a Small Part of C

My Compiler Design PBL project. It reads a C program, finds errors and suggests how to fix them.

## How to run
Save your C program as `test.c` in the same folder, then run:

    python error_detector.py test.c

You need Python 3.8 or newer. No extra libraries.

## Example
    int main() {
        int count = 0
        whlie (count < 5) {
            cont = count + 1;
        }
        return 0;
    }

Output:

    Line 2: missing ';' after '0'. Insert ';'.
    Line 3: unknown word 'whlie'. Did you mean 'while'?
    Line 4: 'cont' is not declared. Did you mean 'count'?
    3 issue(s) found.

## Algorithm
1. Read the source file.
2. Break the code into tokens and report illegal characters and wrong names.
3. Check the grammar using a recursive descent parser.
4. Correct misspelt keywords using edit distance.
5. Store variables in a symbol table and report undeclared, redeclared and type errors.
6. If `;`, `)` or `}` is missing, report it and continue.
7. For bigger errors, skip to the next `;` or `}`.
8. Print each error with its line number and suggestion.

## What it cannot do
It does not support `for` loops, arrays, pointers, structs or other functions.
It cannot find logic or runtime errors.
