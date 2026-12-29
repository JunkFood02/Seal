package com.junkfood.seal.util

import com.junkfood.seal.util.CommandValidator.ValidationError
import com.junkfood.seal.util.CommandValidator.ValidationResult
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CommandValidatorTest {

    @Test
    fun `valid example template passes`() {
        val result = CommandValidator.validate(TEMPLATE_EXAMPLE)
        assertTrue(result is ValidationResult.Valid)
    }

    @Test
    fun `valid multiline template with comments passes`() {
        val template =
            """
            # Download best video up to 1080p
            -f "bv*[height<=1080]+ba/b"
            --no-mtime
            --embed-metadata
            --write-sub
            """
                .trimIndent()
        val result = CommandValidator.validate(template)
        assertTrue(result is ValidationResult.Valid)
    }

    @Test
    fun `empty or comment-only template is rejected`() {
        assertEquals(
            ValidationResult.Invalid(ValidationError.Empty),
            CommandValidator.validate(""),
        )
        assertEquals(
            ValidationResult.Invalid(ValidationError.Empty),
            CommandValidator.validate("   \n# only a comment\n  "),
        )
    }

    @Test
    fun `forbidden exec flags are rejected`() {
        assertEquals(
            ValidationResult.Invalid(ValidationError.ForbiddenExecFlag),
            CommandValidator.validate("""--exec "echo hi""""),
        )
        assertEquals(
            ValidationResult.Invalid(ValidationError.ForbiddenExecFlag),
            CommandValidator.validate("""--exec-before-download="rm -rf /""""),
        )
        assertEquals(
            ValidationResult.Invalid(ValidationError.ForbiddenExecFlag),
            CommandValidator.validate("--no-mtime --exec ls"),
        )
    }

    @Test
    fun `exec word inside quoted value is allowed`() {
        val result = CommandValidator.validate("""--output "%(title)s --exec.%(ext)s"""")
        assertTrue(result is ValidationResult.Valid)
    }

    @Test
    fun `unclosed quote is rejected`() {
        assertEquals(
            ValidationResult.Invalid(ValidationError.UnclosedQuote('"')),
            CommandValidator.validate("""-f "bv*+ba/b"""),
        )
        assertEquals(
            ValidationResult.Invalid(ValidationError.UnclosedQuote('\'')),
            CommandValidator.validate("""--output '%(title)s.%(ext)s"""),
        )
    }

    @Test
    fun `non-option line is rejected with line number`() {
        val template =
            """
            --no-mtime
            echo hello
            """
                .trimIndent()
        assertEquals(
            ValidationResult.Invalid(ValidationError.InvalidOptionLine(lineNumber = 2)),
            CommandValidator.validate(template),
        )
    }
}
