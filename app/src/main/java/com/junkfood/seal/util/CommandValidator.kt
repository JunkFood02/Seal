package com.junkfood.seal.util

/**
 * Validates custom yt-dlp configuration templates before saving or executing.
 *
 * Seal passes templates to yt-dlp via `--config-locations` (never through a system shell).
 * Validation rejects empty templates, malformed quoting, non-option lines, and flags that
 * trigger arbitrary shell/command execution.
 */
object CommandValidator {

    sealed interface ValidationResult {
        data object Valid : ValidationResult

        data class Invalid(val error: ValidationError) : ValidationResult
    }

    sealed interface ValidationError {
        data object Empty : ValidationError

        data object ForbiddenExecFlag : ValidationError

        data class UnclosedQuote(val quoteChar: Char) : ValidationError

        data class InvalidOptionLine(val lineNumber: Int) : ValidationError
    }

    private val FORBIDDEN_OPTIONS =
        setOf(
            "--exec",
            "--exec-before-download",
        )

    fun validate(rawTemplate: String): ValidationResult {
        val lines = rawTemplate.lines()
        val effectiveLines =
            lines.mapIndexedNotNull { index, line ->
                val trimmed = line.trim()
                if (trimmed.isEmpty() || trimmed.startsWith("#")) null
                else (index + 1) to trimmed
            }

        if (effectiveLines.isEmpty()) {
            return ValidationResult.Invalid(ValidationError.Empty)
        }

        for ((lineNumber, line) in effectiveLines) {
            if (!line.startsWith("-")) {
                return ValidationResult.Invalid(ValidationError.InvalidOptionLine(lineNumber))
            }

            val quoteError = findUnclosedQuote(line)
            if (quoteError != null) {
                return ValidationResult.Invalid(ValidationError.UnclosedQuote(quoteError))
            }

            if (containsForbiddenOption(line)) {
                return ValidationResult.Invalid(ValidationError.ForbiddenExecFlag)
            }
        }

        return ValidationResult.Valid
    }

    private fun findUnclosedQuote(line: String): Char? {
        var activeQuote: Char? = null
        var escaped = false
        for (ch in line) {
            if (escaped) {
                escaped = false
                continue
            }
            if (ch == '\\' && activeQuote != '\'') {
                escaped = true
                continue
            }
            if (activeQuote == null) {
                if (ch == '\'' || ch == '"') {
                    activeQuote = ch
                }
            } else if (ch == activeQuote) {
                activeQuote = null
            }
        }
        return activeQuote
    }

    private fun containsForbiddenOption(line: String): Boolean {
        val tokens = tokenizeOutsideQuotes(line)
        return tokens.any { token ->
            val flagName = token.substringBefore('=')
            flagName in FORBIDDEN_OPTIONS
        }
    }

    private fun tokenizeOutsideQuotes(line: String): List<String> {
        val tokens = mutableListOf<String>()
        val current = StringBuilder()
        var activeQuote: Char? = null
        var escaped = false

        for (ch in line) {
            if (escaped) {
                current.append(ch)
                escaped = false
                continue
            }
            if (ch == '\\' && activeQuote != '\'') {
                escaped = true
                continue
            }
            if (activeQuote == null) {
                when {
                    ch == '\'' || ch == '"' -> activeQuote = ch
                    ch.isWhitespace() -> {
                        if (current.isNotEmpty()) {
                            tokens.add(current.toString())
                            current.clear()
                        }
                    }
                    else -> current.append(ch)
                }
            } else if (ch == activeQuote) {
                activeQuote = null
            } else {
                current.append(ch)
            }
        }

        if (current.isNotEmpty()) {
            tokens.add(current.toString())
        }

        return tokens
    }
}
