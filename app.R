library(shiny)
library(plotly)

source("scripts/energy_pca_map.R", local = TRUE)

ui <- fluidPage(
  titlePanel("Energy PCA map"),
  sidebarLayout(
    sidebarPanel(
      selectInput("year", "Year", choices = 1990:2030, selected = 2022),
      selectInput("variables", "Variables for PCA", choices = character(0), multiple = TRUE),
      actionButton("run", "Run PCA", class = "btn-primary"),
      br(),
      p("Choose at least 3 variables. The selected variables are used to build the PCA and to color the world map."),
      p("The app will generate a map and a 3D loading plot for the first three principal components.")
    ),
    mainPanel(
      tabsetPanel(
        tabPanel("Map", plotOutput("map_plot", height = "650px")),
        tabPanel("3D loadings", plotlyOutput("loadings_plot", height = "650px"))
      )
    )
  )
)

server <- function(input, output, session) {
  observe({
    energy <- load_energy_data("results")
    available <- get_available_energy_variables(energy)
    updateSelectInput(session, "variables", choices = available, selected = if (length(input$variables) > 0) input$variables else available[c(1, 2, 3)])
  }, priority = 1000)

  analysis_result <- eventReactive(input$run, {
    req(input$variables)
    if (length(input$variables) < 3) {
      showNotification("Please choose at least 3 variables.", type = "warning")
      return(NULL)
    }

    run_energy_pca_analysis(
      target_year = as.integer(input$year),
      output_dir = "results",
      selected_variables = input$variables,
      create_plots = TRUE,
      return_results = TRUE
    )
  })

  output$map_plot <- renderPlot({
    res <- analysis_result()
    if (is.null(res)) {
      return(NULL)
    }
    res$map_plot
  })

  output$loadings_plot <- renderPlotly({
    res <- analysis_result()
    if (is.null(res)) {
      return(NULL)
    }
    res$loading_plot_3d
  })
}

shinyApp(ui = ui, server = server)
